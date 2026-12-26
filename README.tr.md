# Logo Studio

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.svg">
    <img src="docs/logo.svg" alt="Logo Studio" width="340">
  </picture>
</p>

[English](README.md) | **Türkçe** | [Deutsch](README.de.md)

Zaten kullandığınız yapay zekâ modeliyle logo tasarlamak için bir masaüstü
uygulaması ve bir MCP sunucusu. Siz bir brief doldurursunuz; yapay zekâ birkaç
konsepti temiz SVG olarak çizer, kendi çizimini kontrol eder, siz de final
dosyaları almadan önce logoları gerçek yüzeylerde incelersiniz. Görsel modeli
yok, API anahtarı yok, kendine ait bir bulut servisi yok.

![Logo Studio'da bir konsept: açık zeminde logo, küçük boyutlar, kartvizit ve şapka](docs/concept.png)

Yukarıdaki logo, uygulamanın kendi logosu, Logo Studio ile tasarlandı.

## Ne yapar

- **Brief formu.** Marka adı, ne iş yaptığı, logo türleri, stil, his, renk,
  yazı, kullanılacak fikirler ve kaçınılacaklar.
- **MCP ile herhangi bir yapay zekâ.** `logo-studio` MCP sunucusu bağlanan
  modele ihtiyacı olan her şeyi verir: brief, tasarım kılavuzu, SVG dosyası
  kaydetme, çizip sonuca bakma ve final dosyaları üretme araçları. MCP
  destekleyen her uygulamayla çalışır; tek bir sağlayıcıya bağlı değildir.
- **Logonun yaşayacağı yerde inceleme.** Her konsept açık, koyu, marka rengi ve
  tek renk zeminde, 64/32/16 pikselde, ayrıca kartvizit, şapka, tişört ve
  avatar üzerinde gösterilir.
- **Geri bildirim turları.** Favori seçin, konsept başına not yazın, yeni tur
  veya final dosyaları isteyin.
- **Final dosyalar.** Yazısı vektöre çevrilmiş SVG, şeffaf PNG'ler ve favicon
  seti (`favicon.ico`, `favicon.svg`, 16/32/192/512 piksel, Apple touch icon).
- **Üç dil.** İngilizce, Türkçe ve Almanca; hepsi tek bir dil dosyasından.

![Kartvizit, şapka, tişört ve avatar örnekleri](docs/mockups.png)

## Nasıl çalışır

```
 Logo Studio app  ──  writes brief.json / feedback.json  ──►  ~/logos/<project>/
        ▲                                                          │
        │ shows the files as they appear                            ▼
        └────────────  concepts/*.svg, final/*  ◄──  AI model, through the MCP tools
```

Logolar elle yazılmış SVG'dir. Bu yöntem geometrik, minimal, monogram, rozet
ve wordmark logolara uygundur; maskot, 3D veya resimsel illüstrasyona uygun
değildir.

## Gereksinimler

- macOS veya Windows. Masaüstü uygulaması sistemin web görüntüleyicisini
  [pywebview](https://pywebview.flowrl.com/) ile kullanır. Windows desteği
  yenidir ve henüz bir Windows makinesinde denenmemiştir; MCP sunucusu ve
  script'ler Linux'ta da çalışır.
- Python 3.9 veya üstü
- Önizleme ve PNG üretimi için Chromium tabanlı bir tarayıcı (Chrome, Chromium,
  Brave, Edge) ya da `rsvg-convert`, `resvg` veya `cairosvg`
- Font listeleme ve yazıyı vektöre çevirme için `fontTools`
  (`pip install fonttools`)
- MCP destekleyen bir yapay zekâ uygulaması

## Kurulum

```sh
git clone https://github.com/muraterennar/logo-studio.git
cd logo-studio
python3 scripts/install_desktop.py
```

Kurulum script'i uygulamanın veri klasöründe özel bir Python ortamı (pywebview,
fontTools) oluşturur; ardından macOS'ta `~/Applications` içinde "Logo Studio"
uygulamasını, Windows'ta ise Masaüstünde ve Başlat menüsünde bir "Logo Studio"
kısayolunu kurar (Windows'ta `py scripts\install_desktop.py` ile çalıştırın).
Uygulama klonladığınız klasörden çalışır; o klasörü silmeyin.

Claude Code skill'i olarak da kullanmak için repoyu `~/.claude/skills/logo`
klasörüne klonlayın.

## Yapay zekâ bağlama

Uygulamadaki "Yapay zekâ bağla" sayfasında bu bloklar kopyalanmaya hazır durur.

Çoğu uygulama (Claude Desktop, Cursor, Gemini CLI, LM Studio ve diğerleri)
içinde `mcpServers` bölümü olan bir JSON ayar dosyası okur:

```json
{
  "mcpServers": {
    "logo-studio": {
      "command": "/usr/bin/python3",
      "args": ["/path/to/logo-studio/scripts/mcp_server.py"]
    }
  }
}
```

Claude Code:

```sh
claude mcp add --scope user logo-studio -- /usr/bin/python3 /path/to/logo-studio/scripts/mcp_server.py
```

Codex CLI (`~/.codex/config.toml`):

```toml
[mcp_servers.logo-studio]
command = "/usr/bin/python3"
args = ["/path/to/logo-studio/scripts/mcp_server.py"]
```

## Kullanım

1. Logo Studio'yu açıp bir brief doldurun.
2. Yapay zekâyı çalıştırın. Ayarlar'daki "Logoları kim çizsin?" seçeneği
   uygulamadaki düğmelerin ne yapacağını belirler:
   - **MCP ile bağlı herhangi bir yapay zekâ uygulaması.** O uygulamaya bir kez
     şunu söyleyin: *"Logo Studio'yu dinle ve uygulamadan gönderdiğim işleri
     yap."* Sonrasında Logo Studio'daki düğme yeterlidir. (Bir MCP sunucusu
     uygulamayı kendiliğinden uyandıramaz; uygulamanın dinliyor olması bu
     yüzden gerekir.)
   - **Claude Code, buradan başlatılır.** Düğme Claude Code'u arka planda,
     yalnızca `logo-studio` araçlarıyla sınırlı olarak çalıştırır.
   - **Başka bir komut satırı ajanı.** Düğme sizin girdiğiniz komutu çalıştırır.

   Bağlı bir uygulamaya düz bir cümleyle de sorabilirsiniz: *"Logo Studio'da
   bekleyen işi yap."*
3. Konseptleri inceleyin, favori seçin, not yazın ve yeni tur ya da final
   dosyaları isteyin. Dosyalar `~/logos/<proje>/final/` klasörüne gelir.
4. Artık gerekmeyen bir projeyi kendi sayfasından silebilirsiniz. Proje
   kalıcı olarak silinmez, Çöp Sepeti'ne taşınır.

![Brief formu](docs/brief.png)

## MCP araçları

| Araç | Ne yapar |
|---|---|
| `logo_guidelines` | Tasarım kılavuzunu verir; tasarımdan önce okunur |
| `logo_wait_for_work` | Kullanıcı uygulamada bir düğmeye basana kadar bekler, sonra işi döndürür |
| `logo_next_task` | Bekleyen işleri listeler |
| `logo_list_projects` | Projeleri ve durumlarını listeler |
| `logo_get_project` | Bir projenin brief'i, geri bildirimi, dosyaları ve sıradaki adımı |
| `logo_save_brief` | Proje oluşturur veya brief'i günceller |
| `logo_list_fonts` | Marka adındaki tüm karakterleri içeren kurulu fontlar |
| `logo_write_concept` | Bir konseptin tek bir SVG dosyasını kaydeder |
| `logo_render_preview` | Konseptleri çizip görüntü olarak döndürür |
| `logo_finalize` | Seçilen konsept için SVG, PNG ve favicon dosyalarını üretir |
| `logo_usage` | Token kullanımı ve plan limitleri (yalnızca Claude Code) |
| `logo_open_studio` | Masaüstü uygulamasını açar |

## Proje yapısı

```
DESIGN_GUIDE.md        how to design a logo here; served to every model by logo_guidelines
SKILL.md               wrapper that makes this a Claude Code skill
scripts/
  studio_app.py        the desktop window
  studio.py            its local backend
  mcp_server.py        the MCP server (standard library only)
  runner.py            optional: starts a command-line agent from the app
  preview.py render.py export.py fonts.py   rendering, export, fonts
  i18n.py              reads studio/lang.json
  usage.py statusline.py   optional Claude Code usage panel
studio/
  window.html          the window's interface
  lang.json            every user-facing text, in every language
  mockups/             photos used for the mockups, with CREDITS.md
tests/smoke.py         quick check, no window or AI needed
```

## Diller

Uygulamanın gösterdiği her metin `studio/lang.json` dosyasındadır. Dil eklemek
için `languages` altına dili, `strings` altına bir blok ekleyin; boş
bıraktığınız anahtarlar İngilizceye düşer. `python3 tests/smoke.py` blokların
aynı anahtarlara sahip olduğunu denetler.

## Gizlilik ve güvenlik

- Her şey bilgisayarınızda kalır. Uygulama ağ isteği yapmaz; makineden çıkan
  tek şey, yapay zekâ uygulamanızın kendi modeline gönderdikleridir.
- Uygulamanın arka ucu `127.0.0.1` üzerinde rastgele bir portu dinler ve
  yalnızca her açılışta üretilen anahtarı taşıyan kendi penceresine yanıt
  verir. Tarayıcıdan açılamaz.
- MCP sunucusuyla kaydedilen SVG dosyaları denetlenir: script, olay işleyici,
  gömülü görsel veya dış bağlantı kabul edilmez.
- İsteğe bağlı kullanım paneli, token saymak için Claude Code'un yerel oturum
  dosyalarını okur. Gösterecek bir şey yoksa gizlenir.
- Uygulama Claude Code'u başlattığında ona yalnızca `logo-studio` araçlarını
  verir: kabuk, dosya araçları veya başka MCP sunucuları yoktur.
- "Başka bir komut satırı ajanı", Ayarlar'a yazdığınız komutu sizin kullanıcı
  yetkilerinizle çalıştırır. Yalnızca güvendiğiniz komutları girin.

## Geliştirme

```sh
python3 tests/smoke.py
"$HOME/Library/Application Support/LogoStudio/venv/bin/python" scripts/studio_app.py --selftest /tmp/logo-studio-check
```

İkinci komut gerçek pencereyi açar, sayfalarını gezer ve ekranda ne olduğunun
görüntülerini ve raporunu kaydeder.

## Katkılar ve lisans

Kod: [MIT](LICENSE). Mockup fotoğrafları: CC0,
[`studio/mockups/CREDITS.md`](studio/mockups/CREDITS.md) dosyasında
belirtilmiştir.

Logolar bilgisayarınızda kurulu fontlarla tasarlanır. Bir logoyu ticari olarak
kullanmadan önce fontun lisansını kontrol edin ve marka araştırması yapın:
basit geometrik işaretler tesadüfen var olan markalara benzeyebilir.
