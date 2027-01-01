# CasaHub Network Scanner Pro 1.0.0

Aplicație desktop Windows 10/11 x64, Python 3.12 + PySide6, cu runtime inclus, installer și dezinstalator native. Varianta portabilă extrage runtime temporar și rulează fără instalare, păstrând istoricul lângă EXE. Nu necesită Python instalat separat.

## Utilizare
1. Alege o interfață/rețea detectată sau scrie un IP ori CIDR.
2. Aplicația folosește măștile adaptoarelor și rutele Windows disponibile. Dacă adresa aparține unei rute cunoscute, propune prefixul cel mai specific. O rută VPN nu dovedește masca reală a rețelei remote; confirmă intervalul afișat înainte de scanare. Dacă nu există informații, se propune /32 (un singur IP); de exemplu 192.168.100.10/24 scanează 192.168.100.0/24. 
3. Selectează un profil sau introdu porturi TCP personalizate, inclusiv intervale: 22,80,443,8000-8100. Pentru toate porturile, specifică un singur IP /32. Există o limită de 4096 adrese și 100.000 de verificări per scanare.
4. Apasă Scanează rețeaua și confirmă că deții rețeaua sau ai permisiunea. Anularea oprește programarea de noi verificări; cele deja pornite se încheie în limita timeoutului.
5. Selectează un IP pentru porturile deschise și acces. Dublu click pe serviciu sau Deschide serviciul. Folosește Acces manual pentru alte scheme și porturi. RDP și SMB folosesc clienții Windows; SSH necesită clientul OpenSSH Windows; HTTP/HTTPS browserul.
6. Identifică numele încearcă DNS invers. MAC se citește din cache ARP (de regulă disponibil numai pe segmentul local). Export CSV și istoric local disponibil.

### Profilul servicii
Include Proxmox 8006, Portainer 9443/9000, Docker API 2375/2376 (raport doar, fără operațiuni API), Home Assistant 8123, Nginx Proxy Manager 81, CasaHub Cloud 8186, Dashboard 3090, SSH, SMB, RDP, servicii web, MQTT, Ollama și alte porturi uzuale. Denumirile sunt estimări bazate pe port, nu identificări certe. Pentru Docker pot fi căutate și alte porturi publicate din intervalele personalizate; aplicația nu inventariază containerele prin Docker API. Nu verifică parole, nu modifică infrastructura și nu oferă acces fără autentificare.

## Limite
- IPv4, ICMP și TCP connect; fără scanare UDP/IPv6 sau identificare criptografică a aplicației la distanță.
- O adresă fără ICMP și fără porturile TCP verificate deschise poate rămâne nedetectată; nu se afirmă că este offline.
- Un IP singur nu codifică netmask-ul; alegerea automată are nevoie de datele locale de rutare.
- MAC din ARP poate fi temporar sau indisponibil. Numele DNS se obțin manual și depind de DNS.
- Executabilele sunt nesemnate digital, compilate pentru Windows din Linux; verificarea efectivă a instalării și lansării pe Windows rămâne necesară.
- Instalatorul dezinstalează strict fișierele sale din manifest; utilizatorul poate păstra sau elimina datele locale cunoscute, fișierele necunoscute sunt păstrate.

## Build
Pe Windows: rulează Build-Windows.ps1 (Python 3.12 și Go 1.24+ doar pe calculatorul de build). Teste: `python -m unittest discover -s tests -v` cu PySide6 Essentials și psutil, PYTHONPATH=src.
