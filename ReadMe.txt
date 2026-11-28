MULTIMARKETPLATFORM - CONFIGURAZIONE PORTABILE
============================================================

1. STRUTTURA E PRINCIPIO

Un unico progetto per locale, cloud e futuro eseguibile desktop.
config.py definisce tutti i percorsi. BASE_DIR contiene codice e risorse
in sola lettura; DATA_DIR contiene i dati modificabili e persistenti.
I provider, i calcoli finanziari, il catalogo, lo schema SQL e la logica
vanilla di download restano invariati. Avviare main.py non scarica dati.

Variabili:
  BASE_DIR             cartella sorgenti o risorse PyInstaller
  ASSETS_DIR           logo e risorse Dash
  AUTH_TEMPLATES_DIR   pagine HTML di autenticazione
  AUTH_STATIC_DIR      CSS di autenticazione
  DATA_DIR             cartella persistente modificabile
  DB_PATH              DATA_DIR/market_data.db
  MOCK_DB_PATH         DATA_DIR/market_data_mock.db
  AUTH_DB_PATH         DATA_DIR/users_auth.sqlite3
  AUTH_SECRET_PATH     DATA_DIR/.flask-secret (solo se chiave su file)

MFE_ENV puo' essere local, cloud o desktop. Se assente, il programma
riconosce PyInstaller (sys.frozen) e Render (RENDER=true); altrimenti
usa local. DATA_DIR, se impostata, deve essere un percorso assoluto.
Sul cloud DATA_DIR e MFE_SECRET_KEY sono obbligatorie per l'app protetta.

2. MIGRAZIONE DELLA TUA INSTALLAZIONE LOCALE (PRIMA DI AVVIARE)

Chiudi la dashboard e qualsiasi processo di aggiornamento. Conserva una
copia di sicurezza dell'intero vecchio progetto in una posizione privata.
Questo ZIP contiene il codice e le risorse, NON i database o le chiavi.
Nello ZIP ricevuto non erano presenti market_data.db e market_data_mock.db.

Puoi sovrascrivere soltanto i file aggiornati del progetto esistente:
  config.py, main.py, authentication/settings.py,
  authentication/__init__.py, authentication/views.py,
  requirements.txt, .gitignore, ReadMe.txt.
Mantieni i database finanziari e users_auth.sqlite3 che possiedi gia'.

IMPORTANTE: la precedente chiave instance/.flask-secret serve anche a
cifrare i segreti OTP. Non rigenerarla se vuoi mantenere gli account.
Se hai usato una chiave da variabile d'ambiente, mantieni quella stessa
variabile. Altrimenti, dalla radice del vecchio progetto, su macOS:

  mkdir -p database
  cp -n instance/.flask-secret database/.flask-secret
  chmod 600 database/.flask-secret
  cmp -s instance/.flask-secret database/.flask-secret && echo 'Chiave identica'

Non sovrascrivere una chiave differente. Solo dopo aver verificato che
la chiave sia identica, aver conservato un backup e testato login/OTP,
puoi togliere instance/ dal progetto. Non pubblicare mai la chiave.
Se usi una nuova cartella del progetto, copia anche users_auth.sqlite3
nella nuova DATA_DIR insieme alla medesima chiave (in privato).
In una nuova installazione senza utenti, il programma crea una nuova
chiave locale e il database utenti al primo avvio. Se il database
utenti esiste ma manca la chiave, l'avvio si interrompe intenzionalmente.

3. AVVIO LOCALE

Dalla radice MultiMarketPlatform:
  python3 -m venv .venv                 # se non esiste gia'
  source .venv/bin/activate             # su macOS
  python -m pip install -r requirements.txt

Se hai gia' i due database finanziari, copiali in database/ e non devi
riscaricarli. Se non li possiedi, puoi crearli con:
  python -m database.data_manager       # Yahoo + fallback mock
  python -m database.data_manager --mock # archivio simulato completo

Per una dimostrazione senza rete, se manca anche il catalogo reale:
  python -m database.data_manager --catalog-only
  python -m database.data_manager --mock

  python main.py
  Browser: http://127.0.0.1:8070/

Il server locale rimane su loopback, debug=False. DATA_DIR non deve
essere impostata per l'uso locale standard.

4. CLOUD (es. Render)

Carica il codice su un repository privato. Non caricare database utenti,
chiavi, .venv o file .env. .gitignore esclude anche i database finanziari:
vanno copiati sul disco persistente oppure creati sul server.
Configura un servizio Python, una singola istanza e un disco persistente
montato ad esempio in /var/data. Imposta nel servizio:
  MFE_ENV=cloud
  DATA_DIR=/var/data
  MFE_SECRET_KEY=<chiave casuale permanente, almeno 32 caratteri>
Non inserire il valore della chiave nel repository o in questo README.
Per crearne una nuova, solo per una nuova installazione senza utenti:
  python -c 'import secrets; print(secrets.token_urlsafe(48))'
Inserisci il risultato direttamente nell'interfaccia protetta del server.
Con un DB utenti esistente occorre usare la sua chiave originale.
Il cloud forza cookie Secure (HTTPS) e non consente l'avvio senza il
package authentication.

Build command: pip install -r requirements.txt
Start command: gunicorn main:server --bind 0.0.0.0:$PORT --workers 1

PRIMA di avviare Gunicorn, il database finanziario reale deve contenere
le sei tabelle. Copialo nel disco persistente oppure inizializzalo con
python -m database.data_manager nel contesto del servizio in esecuzione,
con le stesse variabili e accesso al disco. Per il primo deploy puoi
anteporre python -m database.data_manager --catalog-only al comando di
avvio (crea solo lo schema/catalogo, nessun download). Poi popola i dati
manualmente e riavvia l'app per ricaricare il catalogo se e' cambiato.
Il disco non e' automaticamente accessibile da un servizio separato;
non usare un build job per inizializzare dati persistenti.
Nessuna sincronizzazione automatica tra database locale e cloud.
Un filesystem effimero non e' adatto a conservare utenti e prezzi.
Prima di pubblicare: collaudare HTTPS, login/OTP, backup, autorizzazioni,
accesso a Yahoo Finance e condizioni d'uso dei dati.

5. FUTURO ESEGUIBILE DESKTOP

Il percorso delle risorse e' compatibile con PyInstaller (sys._MEIPASS).
Il percorso dei dati e' esterno al bundle, per ogni utente:
  macOS:   ~/Library/Application Support/MultiMarketPlatform/
  Windows: %LOCALAPPDATA%/MultiMarketPlatform/
  Linux:   ${XDG_DATA_HOME:-~/.local/share}/MultiMarketPlatform/
DATA_DIR puo' comunque essere configurato esplicitamente.

Per il futuro packaging includere assets/, authentication/templates/,
authentication/static/ nella stessa struttura relativa al bundle.
Non includere chiavi o database utenti. Prima del primo avvio desktop
copiare i due database finanziari in DATA_DIR oppure generarli con lo
stesso data manager (MFE_ENV=desktop in ambiente Python).
Gli utenti vengono creati separatamente per installazione.
Il codice di gestione percorsi e' pronto; il launcher, il file .spec,
la compilazione .app/.exe e il collaudo sul sistema target sono passaggi
successivi, NON inclusi in questo intervento.

6. CARTELLE RIMOSSE

tests/: test di sviluppo, non importati dalla dashboard. Conserva la
vecchia copia separatamente se vuoi; pytest non e' una dipendenza runtime.
instance/: non viene piu' utilizzata. La chiave locale sta in DATA_DIR.
.venv/, __pycache__/, .DS_Store e metadati macOS: esclusi dallo ZIP.
Flask riceve DATA_DIR come instance_path, senza creare instance/.
