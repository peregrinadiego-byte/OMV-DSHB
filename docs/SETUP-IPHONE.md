# Configuración en iPhone (Scriptable + PWA)

## 1. Widgets en Scriptable

1. Instala la app **Scriptable** en tu iPhone.
2. Copia el contenido de `scriptable/OMV-Hub-Widget.js` en un nuevo script llamado `OMV Hub Widget`.
3. Copia el contenido de `scriptable/OMV-Hub-Interactive.js` en un nuevo script llamado `OMV Hub App`.
4. Ejecuta **OMV Hub App** una vez y elige **⚙️ Configurar URL / Token** para guardar tu URL de Tailscale (`https://<tu-nodo>.ts.net` o `http://100.102.68.26:8088`) y tu `X-Hub-Token` en el **Keychain** de iOS.
5. En la pantalla de inicio del iPhone, agrega un widget de **Scriptable** (Pequeño, Mediano o Grande) y selecciona `OMV Hub Widget`.
   - También puedes pasar `URL|TOKEN` en el campo *Parameter* del widget para sobrescribir la configuración.

## 2. Dashboard Web como App (PWA)

1. Abre en Safari `https://peregrinadiego-byte.github.io/OMV-DSHB/` (o directamente tu URL HTTPS de Tailscale).
2. Toca **⚙ Configuración** e introduce tu URL del Hub y Token.
3. Toca el botón **Compartir** de Safari → **Agregar a inicio** (*Add to Home Screen*).
