//go:build windows

package main

import (
	"archive/zip"
	"bytes"
	_ "embed"
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"unsafe"
)

//go:embed payload.zip
var payload []byte

// Compiled into each executable; never inferred from its name.
var buildMode = "setup"

func msg(s string) {
	a, _ := syscall.UTF16PtrFromString(s)
	b, _ := syscall.UTF16PtrFromString("CasaHub Setup")
	syscall.NewLazyDLL("user32.dll").NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(a)), uintptr(unsafe.Pointer(b)), 0x40)
}
func extract(root string) error {
	r, e := zip.NewReader(bytes.NewReader(payload), int64(len(payload)))
	if e != nil {
		return e
	}
	for _, f := range r.File {
		p := filepath.Join(root, filepath.FromSlash(f.Name))
		rel, e := filepath.Rel(root, p)
		if e != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) {
			return fmt.Errorf("Invalid archive path")
		}
		if f.FileInfo().IsDir() {
			os.MkdirAll(p, 0755)
			continue
		}
		if e = os.MkdirAll(filepath.Dir(p), 0755); e != nil {
			return e
		}
		in, e := f.Open()
		if e != nil {
			return e
		}
		out, e := os.Create(p)
		if e != nil {
			in.Close()
			return e
		}
		_, e = io.Copy(out, in)
		out.Close()
		in.Close()
		if e != nil {
			return e
		}
	}
	return nil
}
func main() {
	prefix := "CasaHub-network-setup-"
	if buildMode == "portable" {
		prefix = "CasaHub-network-portable-"
	}
	root, e := os.MkdirTemp("", prefix)
	if e != nil {
		msg(e.Error())
		return
	}
	defer os.RemoveAll(root)
	if e = extract(root); e != nil {
		msg(e.Error())
		return
	}
	if buildMode == "portable" {
		runPortable(root)
		return
	}
	script := "install.py"
	c := exec.Command(filepath.Join(root, "python.exe"), filepath.Join(root, script))
	c.Dir = root
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
	out, e := c.CombinedOutput()
	if e != nil {
		if x, ok := e.(*exec.ExitError); !ok || x.ExitCode() != 1 {
			msg("Execuție incompletă: " + e.Error() + " " + string(out))
		}
		return
	}
	data, e := os.ReadFile(filepath.Join(root, "launch-request.json"))
	if os.IsNotExist(e) {
		return
	}
	if e != nil {
		msg(e.Error())
		return
	}
	var request struct {
		Root string `json:"root"`
	}
	if e = json.Unmarshal(data, &request); e != nil {
		msg(e.Error())
		return
	}
	target := filepath.Join(request.Root, "CasaHub.exe")
	if !filepath.IsAbs(request.Root) || filepath.Base(request.Root) != "CasaHub Network Scanner Pro" {
		msg("Locație de pornire invalidă")
		return
	}
	if _, e = os.Stat(target); e != nil {
		msg(e.Error())
		return
	}
	if e = os.RemoveAll(root); e != nil {
		fmt.Fprintln(os.Stderr, e)
	}
	launch := exec.Command(target)
	launch.Dir = request.Root
	launch.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x00000200}
	if e = launch.Start(); e != nil {
		msg("Pornirea aplicației a eșuat: " + e.Error())
		return
	}
	_ = launch.Process.Release()
}

func runPortable(root string) {
	self, e := os.Executable()
	if e != nil {
		msg(e.Error())
		return
	}
	dataDir := filepath.Join(filepath.Dir(self), "CasaHub-Network-Portable-Data")
	if e = os.MkdirAll(dataDir, 0700); e != nil {
		msg("Nu pot scrie în folderul portabil: " + e.Error())
		return
	}
	logPath := filepath.Join(dataDir, "startup.log")
	f, e := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0600)
	if e != nil {
		msg(e.Error())
		return
	}
	defer f.Close()
	c := exec.Command(filepath.Join(root, "python.exe"), "-u", filepath.Join(root, "startup.py"))
	c.Dir = root
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
	c.Env = append(os.Environ(), "CASAHUB_PORTABLE_DATA="+dataDir)
	c.Stderr = f
	c.Stdout = f
	if e = c.Run(); e != nil {
		msg("Versiunea portabilă nu a pornit: " + e.Error() + "\nJurnal: " + logPath)
	}
}
