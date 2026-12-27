# Hidromotic para Home Assistant

Esta integración permite controlar desde Home Assistant las computadoras de riego
CHI Smart y CHI Smart Mini de [Hidromotic](https://www.hidromotic.com.ar).

Antes de agregar la integración, configurá el equipo y sus salidas desde el
[portal de Hidromotic](https://sites.google.com/hidromotic.com.ar/chismart/inicio).
Home Assistant mostrará las entidades correspondientes a los recursos
configurados en el CHI.

## Instalación mediante Marketplace

1. En Home Assistant 2026.11 o posterior, abrí **Ajustes > Marketplace**.
2. Entrá en **Integraciones** y buscá **Hidromotic** en el catálogo.
3. Abrí **Hidromotic** para consultar sus detalles.
4. Seleccioná **Descargar**.
5. Reiniciá Home Assistant.

El Marketplace reemplaza a HACS desde Home Assistant 2026.11 y conserva el mismo
catálogo. Si usás Home Assistant 2026.10 o anterior, seguí usando
[HACS](https://www.hacs.xyz/): abrí **HACS > Integraciones**, buscá
**Hidromotic** y seleccioná **Descargar**.

Para actualizarla, abrí **Ajustes > Marketplace > Integraciones**, buscá
**Hidromotic** e instalá la actualización disponible. Reiniciá Home Assistant
para aplicar los cambios. En versiones anteriores, realizá la actualización
desde **HACS > Integraciones**.

## Configuración

1. En Home Assistant, abrí **Ajustes > Dispositivos y servicios**.
2. Seleccioná **Añadir integración** y buscá **Hidromotic**.
3. Elegí el método de conexión:
   - **Local**: ingresá la dirección IP o el nombre de host del CHI en la red
     local. No incluyas `http://` ni `https://`. Se recomienda una reserva DHCP.
   - **Cloud**: ingresá el usuario y la contraseña de la cuenta de
     [hidromotic.com](https://hidromotic.com/) asociada al CHI.
4. Confirmá para finalizar. Para Local, el CHI debe ser accesible desde Home
   Assistant. Para Cloud, Home Assistant necesita acceso a Internet.
   Si una cuenta Cloud tiene más de un CHI, seleccioná el equipo que querés
   agregar.

La conexión Cloud utiliza el inicio de sesión y el protocolo JSON del nuevo
portal de Hidromotic. Recibe el estado del CHI y sus actualizaciones en tiempo
real; si detecta una actualización perdida, solicita una resincronización.
Si el CHI queda fuera de línea o deja de responder, las entidades se marcan
como no disponibles aunque la conexión con el portal siga abierta. Las entradas
ya configuradas conservan el ID de su CHI para no controlar otro equipo de la
misma cuenta. Este cambio no afecta la conexión Local.
Si las credenciales Cloud cambian, Home Assistant solicita reautenticación sin
eliminar la entrada.

### Cambiar el modo de conexión

No es necesario eliminar la integración para cambiar entre Local y Cloud. En
**Ajustes > Dispositivos y servicios > Integraciones**, abrí el menú de Hidromotic
y seleccioná **Reconfigurar**. Elegí el nuevo modo y completá sus datos. Al
cambiar a Cloud se solicita nuevamente la contraseña de la cuenta; al cambiar a
Local, ingresá la dirección IP o el nombre de host del CHI. La integración
verifica que el dispositivo sea el mismo antes de guardar el cambio.

## Uso

Las entidades disponibles dependen de la configuración del CHI. La integración
puede crear:

- **Interruptores** para zonas de riego, programas, tanques, piscinas, mangueras
  e HidroCiclón, además del control general de riego automático.
- **Selectores de modo** para elegir entre manual y automático en cada tanque
  que tenga un flotante configurado.
- **Controles numéricos** para ajustar en minutos la duración de las zonas,
  piscinas, tanques y cada zona de los programas de riego.
- **Sensores** de estado de bomba, nivel de tanque, entradas físicas y datos de
  diagnóstico y conectividad: Wi-Fi, MQTT, versiones del sistema, memoria y
  punto de acceso del CHI, modo de conexión y usuario de Hidromotic. También se
  muestran el programa activo, su zona actual y el tiempo restante.
- **Botones de diagnóstico** para reiniciar el dispositivo o solicitar una
  nueva sincronización sin reiniciarlo.
- **Indicador de error Cloud** cuando el portal rechaza un cambio de
  configuración.

En la información del dispositivo también se muestran la versión de la
integración, el modo de conexión y, para Cloud, el usuario de Hidromotic. El ID
del CHI aparece como número de serie. Estos datos también siguen disponibles
como sensores.

Podés usar los interruptores y controles desde la página del dispositivo,
agregarlos a un panel o incorporarlos en automatizaciones y escenas. Los cambios
de duración se envían al CHI; las entidades reflejan los recursos configurados
en el equipo.

Tené en cuenta que activar o desactivar una salida puede poner en marcha o
detener equipos y el riego físico. Verificá la instalación y las condiciones de
riego antes de automatizar esos controles. Usá el botón de reinicio únicamente
cuando necesites reiniciar el CHI.

Desde **Ajustes > Dispositivos y servicios > Hidromotic > Diagnóstico** podés
descargar información técnica con las credenciales redactadas.

## Registros de depuración

Para obtener registros detallados de la integración, agregá esta configuración
a `configuration.yaml`:

```yaml
logger:
  default: warning
  logs:
    custom_components.hidromotic: debug
```

Si ya tenés una sección `logger:`, agregá `custom_components.hidromotic: debug`
dentro de `logs:` en lugar de crear una segunda sección. Después, reiniciá Home
Assistant. Los mensajes de la integración aparecerán en **Ajustes > Sistema >
Registros**; buscá `custom_components.hidromotic`.

El nivel DEBUG incluye detalles del protocolo y tramas binarias para facilitar
el diagnóstico. Las credenciales de campos reconocidos se ocultan, pero revisá
y redactá los registros antes de compartirlos.

## Ayuda y créditos

Para aprender a configurar la computadora de riego, consultá el
[portal de Hidromotic](https://sites.google.com/hidromotic.com.ar/chismart/inicio).
Si encontrás un problema con la integración, abrí un
[issue en GitHub](https://github.com/demonio669/hidromotic/issues).

Este trabajo se basa en el [trabajo de Juan Manuel](https://github.com/bulju) y
en el [pull request de Home Assistant Core](https://github.com/home-assistant/core/pull/160615).
