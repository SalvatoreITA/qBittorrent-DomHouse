# 🧲 qBittorrent (DomHouse)

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://github.com/hacs/integration)
[![version](https://img.shields.io/badge/version-v1.0.0-blue.svg)](https://github.com/SalvatoreITA/qBittorrent-DomHouse/releases)
[![license](https://img.shields.io/badge/license-Apache_2.0-yellow.svg)](LICENSE)
[![maintainer](https://img.shields.io/badge/maintainer-Salvatore_Lentini_--_DomHouse.it-green.svg)](https://www.domhouse.it)

## 📖 Descrizione

Versione personalizzata dell'integrazione **qBittorrent** di Home Assistant: quando un download finisce ricevi una **notifica push con i pulsanti per eliminare il torrent**, senza aprire qBittorrent.

![Esempio di notifica](images/preview.png)

**Indice:** [Caratteristiche](#caratteristiche) · [Requisiti](#requisiti) · [Installazione](#installazione) · [Notifiche](#notifiche) · [Entità](#entita) · [Azioni ed eventi](#azioni) · [Problemi comuni](#problemi) · [Tornare all'ufficiale](#ritorno)

<a id="caratteristiche"></a>

## ✨ Caratteristiche

- **Notifica a download completato**, con nome, dimensione e categoria.
- **🗑️ Rimuovi torrent**: lo toglie da qBittorrent e lascia i file scaricati.
- **❌ Rimuovi + file**: elimina anche i file dal disco. Il pulsante si può nascondere.
- **Conferma**: dopo il tocco la notifica viene sostituita dall'esito, su tutti i telefoni.
- **Tutto dall'interfaccia**: niente YAML, webhook o blueprint.
- **Azione `qbittorrent.delete_torrent`** ed **eventi** da usare nelle tue automazioni.
- **Tutto il resto come l'originale**: sensori, interruttore della velocità alternativa e azioni.

<a id="requisiti"></a>

## 📋 Requisiti

- Home Assistant **2026.11** o successivo.
- **qBittorrent** con la **WebUI** attiva e raggiungibile da Home Assistant.
- L'**app Home Assistant** sul telefono, per i pulsanti nella notifica.

<a id="installazione"></a>

## 📦 Installazione

Questo componente **prende il posto** di quello ufficiale: se qBittorrent è già configurato, la configurazione e le entità restano e non devi reinserire nulla.

### Opzione A — HACS (consigliata)

1. In HACS apri il menu **⋮ → Repository personalizzati**.
2. Incolla `https://github.com/SalvatoreITA/qBittorrent-DomHouse`, tipo **Integrazione**, poi **Aggiungi**.
3. Cerca **qBittorrent (DomHouse)**, installalo e **riavvia** Home Assistant.

### Opzione B — Manuale

1. Copia la cartella `custom_components/qbittorrent/` dentro `config/custom_components/`.
2. **Riavvia** Home Assistant.

Se non avevi ancora qBittorrent, vai in **Impostazioni → Dispositivi e servizi → Aggiungi integrazione**, cerca **qBittorrent** e inserisci indirizzo della WebUI, nome utente e password.

<a id="notifiche"></a>

## 🔔 Notifiche

Vai in **Impostazioni → Dispositivi e servizi → qBittorrent → Configura**:

| Opzione | Descrizione |
| ----- | ----- |
| **Notifica a download completato** | Accende o spegne le notifiche. |
| **Dispositivi notifica push** | I telefoni con l'app Home Assistant. |
| **Altri servizi notifica push** | Facoltativo: ad esempio `notify.telegram`, anche senza `notify.`. |
| **Mostra il pulsante "Rimuovi + file"** | Spegnilo se non vuoi eliminare i file per sbaglio. |

> ⚠️ **Rimuovi + file** elimina i file dal disco **senza chiedere conferma**.

I download vengono controllati ogni 30 secondi, quindi la notifica può arrivare con un piccolo ritardo. Quelli finiti mentre Home Assistant è spento non vengono notificati.

<a id="entita"></a>

## 📊 Entità create

Le stesse dell'integrazione ufficiale: stato, stato connessione, velocità di download e upload con i relativi limiti, totali scaricati e caricati, rapporto globale, numero di torrent (tutti, attivi, inattivi, in pausa, in errore) e l'interruttore **Velocità alternativa**.

<a id="azioni"></a>

## ⚙️ Azioni ed eventi

Per eliminare un torrent da uno script o da un'automazione:

```yaml
action: qbittorrent.delete_torrent
data:
  torrent_hash: "8c212779b4abde7c6bc608063a0d008b7e40ce32"
  delete_files: false
```

Con più istanze di qBittorrent puoi indicare anche `device_id`. Restano disponibili `qbittorrent.get_torrents` e `qbittorrent.get_all_torrents`.

| Evento | Quando | Dati |
| ----- | ----- | ----- |
| `qbittorrent_torrent_completed` | Un download è finito | `entry_id`, `hash`, `name`, `size`, `category`, `save_path`, `content_path` |
| `qbittorrent_torrent_deleted` | Eliminato con un pulsante della notifica | `entry_id`, `hash`, `name`, `delete_files` |

<a id="problemi"></a>

## 🔧 Problemi comuni

- **La notifica non arriva**: controlla di aver scelto il telefono in **Configura**. Se lo hai rinominato, scrivi il servizio a mano in **Altri servizi notifica push**.
- **Non vedo i pulsanti**: tieni premuta o espandi la notifica. Su Telegram e altri servizi i pulsanti non sono disponibili.
- **Ricevo due notifiche**: hai ancora attiva una vecchia automazione per i download completati.
- **"We found a custom integration qbittorrent…"** nel log: è l'avviso normale di Home Assistant per tutti i custom component.

<a id="ritorno"></a>

## ↩️ Tornare all'integrazione ufficiale

Disinstalla da HACS, oppure elimina `config/custom_components/qbittorrent/`, e riavvia. Configurazione ed entità restano. Finché usi questa versione, gli aggiornamenti dell'integrazione ufficiale non vengono applicati.

## ☕ Supporta il Progetto

Ogni piccolo supporto fa un'enorme differenza: mi aiuta a mantenere vivo l'entusiasmo e mi stimola a creare e condividere nuove soluzioni per la community. Grazie di cuore per il tuo aiuto! 🚀

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/salvatore_dh)

## 📄 Licenza

Deriva dall'integrazione qBittorrent di [Home Assistant](https://github.com/home-assistant/core) ed è distribuito con la stessa licenza, [Apache 2.0](LICENSE). Le modifiche sono elencate in [NOTICE](NOTICE). Progetto non affiliato a qBittorrent o a Home Assistant.

## ❤️ Crediti
Sviluppato da [Salvatore Lentini - DomHouse.it](https://www.domhouse.it)
