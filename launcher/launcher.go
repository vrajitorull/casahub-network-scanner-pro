//go:build windows

package main

import (
	"encoding/json"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

var user32 = syscall.NewLazyDLL("user32.dll")

func msg(s string) {
	a, _ := syscall.UTF16PtrFromString(s)
	b, _ := syscall.UTF16PtrFromString("CasaHub Network Scanner Pro")
	user32.NewProc("MessageBoxW").Call(0, uintptr(unsafe.Pointer(a)), uintptr(unsafe.Pointer(b)), 0x00010040)
}
func run(root, script string, args ...string) error {
	c := exec.Command(filepath.Join(root, "python.exe"), append([]string{filepath.Join(root, script)}, args...)...)
	c.Dir = root
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
	out, e := c.CombinedOutput()
	if e != nil {
		return fmt.Errorf("%v: %s", e, string(out))
	}
	return nil
}
func copyFile(a, b string) error {
	f, e := os.Open(a)
	if e != nil {
		return e
	}
	defer f.Close()
	o, e := os.Create(b)
	if e != nil {
		return e
	}
	_, e = io.Copy(o, f)
	o.Close()
	return e
}

type marker struct {
	Product string   `json:"product"`
	Files   []string `json:"files"`
}

func validate(root string) (marker, error) {
	var m marker
	if !filepath.IsAbs(root) || filepath.Base(root) != "CasaHub Network Scanner Pro" {
		return m, fmt.Errorf("Locație invalidă")
	}
	b, e := os.ReadFile(filepath.Join(root, ".casahub-install.json"))
	if e != nil {
		return m, e
	}
	e = json.Unmarshal(b, &m)
	if e != nil || m.Product != "CasaHub Network Scanner Pro" {
		return m, fmt.Errorf("Marker invalid")
	}
	return m, nil
}
func isReparse(p string) bool {
	u, e := syscall.UTF16PtrFromString(p)
	if e != nil {
		return true
	}
	v, e := syscall.GetFileAttributes(u)
	return e != nil || v&0x400 != 0
}
func safe(root, p string) bool {
	for x := p; ; x = filepath.Dir(x) {
		if _, e := os.Lstat(x); e == nil && isReparse(x) {
			return false
		}
		if x == root {
			return true
		}
		if x == filepath.Dir(x) {
			return false
		}
	}
}
func cleanup(root string) error {
	m, e := validate(root)
	if e != nil {
		return e
	}
	dirs := map[string]bool{}
	errors := 0
	for _, rel := range m.Files {
		p := filepath.Join(root, filepath.FromSlash(rel))
		r, e := filepath.Rel(root, p)
		if e != nil || r == "." || r == ".." || strings.HasPrefix(r, ".."+string(os.PathSeparator)) || !safe(root, p) {
			errors++
			continue
		}
		if info, e := os.Lstat(p); e == nil {
			if info.IsDir() {
				errors++
				continue
			}
			if e = os.Remove(p); e != nil {
				errors++
				continue
			}
		}
		for d := filepath.Dir(p); d != root; d = filepath.Dir(d) {
			dirs[d] = true
		}
	}
	for i := 0; i < 20; i++ {
		for d := range dirs {
			if os.Remove(d) == nil {
				delete(dirs, d)
			}
		}
	}
	if errors > 0 {
		return fmt.Errorf("%d fișiere nu au putut fi eliminate. Închide aplicația și repetă dezinstalarea.", errors)
	}
	os.Remove(filepath.Join(root, ".casahub-install.json"))
	os.Remove(root)
	return nil
}
func main() {
	self, e := os.Executable()
	if e != nil {
		msg(e.Error())
		return
	}
	root := filepath.Dir(self)
	if len(os.Args) == 3 && os.Args[1] == "--cleanup" {
		root = os.Args[2]
		defer func() {
			c := exec.Command("powershell.exe", "-NoProfile", "-NonInteractive", "-Command", `Wait-Process -Id $env:CH_HELPER_PID -ErrorAction SilentlyContinue; Remove-Item -LiteralPath $env:CH_HELPER -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath (Split-Path $env:CH_HELPER) -ErrorAction SilentlyContinue`)
			c.Env = append(os.Environ(), fmt.Sprintf("CH_HELPER_PID=%d", os.Getpid()), "CH_HELPER="+self)
			c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
			_ = c.Start()
		}()
		if _, e = validate(root); e != nil {
			msg(e.Error())
			return
		}
		time.Sleep(750 * time.Millisecond)
		if e = run(root, "install.py", "--uninstall"); e != nil {
			return
		}
		time.Sleep(500 * time.Millisecond)
		if e = cleanup(root); e != nil {
			msg(e.Error())
		} else {
			c := exec.Command("reg.exe", "delete", `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\CasaHub-Network-Scanner-Pro`, "/f")
			c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true}
			_ = c.Run()
			if _, err := os.Stat(root); err == nil {
				msg("Dezinstalare finalizată. Folderul conține fișiere neadministrate, păstrate pentru siguranță: " + root)
			} else {
				msg("Dezinstalare finalizată. Folderul de instalare a fost eliminat.")
			}
		}
		return
	}
	if strings.EqualFold(filepath.Base(self), "Uninstall.exe") {
		if _, e = validate(root); e != nil {
			msg(e.Error())
			return
		}
		tmp, e := os.MkdirTemp("", "CasaHub-network-uninstall-")
		if e != nil {
			msg(e.Error())
			return
		}
		helper := filepath.Join(tmp, "helper.exe")
		if e = copyFile(self, helper); e != nil {
			msg(e.Error())
			return
		}
		c := exec.Command(helper, "--cleanup", root)
		if e = c.Start(); e != nil {
			msg(e.Error())
		}
		return
	}
	if e = runApp(root); e != nil {
		msg("Aplicația nu a pornit. " + e.Error())
	}
}
func runApp(root string) error {
	base := os.Getenv("LOCALAPPDATA")
	if base == "" {
		base = os.TempDir()
	}
	dir := filepath.Join(base, "CasaHub-Network-Scanner-Pro-Data")
	if e := os.MkdirAll(dir, 0700); e != nil {
		return e
	}
	logPath := filepath.Join(dir, "startup.log")
	f, e := os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0600)
	if e != nil {
		return e
	}
	defer f.Close()
	fmt.Fprintf(f, "\n%s | Launcher: %s\n", time.Now().Format(time.RFC3339), root)
	c := exec.Command(filepath.Join(root, "python.exe"), "-u", filepath.Join(root, "startup.py"))
	c.Dir = root
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: 0x08000000}
	c.Stdout = f
	c.Stderr = f
	if e = c.Run(); e != nil {
		fmt.Fprintln(f, e)
		return fmt.Errorf("%v\nJurnal: %s", e, logPath)
	}
	return nil
}
