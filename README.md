# IPtoSAT
ENIGMA2 PLUGIN IPtoSAT

## Almacenamiento y listas de canales

IPtoSAT utiliza los puntos de montaje locales activos, dando preferencia a
`/media/usb` y `/media/hdd`. Si el dispositivo cambia de punto de montaje,
busque allí las copias anteriores; no se trasladan automáticamente. Si no
hay almacenamiento local utilizable, el instalador de listas usa `/tmp` y
deshabilita la restauración de copias. Los errores de acceso se muestran y
se registran en `/tmp/IPToSAT.log`.

## Cambio de suscripción

En la pantalla de asignación, PLAY muestra la ayuda: VOLUMEN + alterna las
dos suscripciones usando los archivos de `AlternateList`, y VOLUMEN −
sustituye la suscripción activa con los de `ChangeSuscriptionList`, previa
confirmación. La otra suscripción se conserva. Si no se aporta un
`iptosat.json`, la suscripción nueva comienza sin canales asignados.

Al alternar se restauran las asignaciones, el tipo de categorías y sus
selecciones correspondientes. Los bouquets generados para cada suscripción
se mantienen disponibles al importar la otra; el cambio no inicia una
importación automáticamente. Los bouquets anteriores al cambio se conservan
sin atribuirlos automáticamente a ninguna suscripción.

La opción de eliminar previamente los bouquets de IPtoSAT elimina los de ambas
suscripciones antes de la importación manual o programada y genera los de la
suscripción activa. Déjela desactivada para conservarlos. Elegir «ninguna»
como tipo de categorías también elimina los bouquets IPtoSAT Norhap de ambas
suscripciones. Los demás bouquets y archivos se conservan.

Si falla el borrado o la generación, se intenta restaurar los bouquets y su
índice. Si falla la restauración, conserve el directorio
`.iptosat-bouquets-*` indicado en el registro: contiene datos privados. Un
corte de energía durante la operación requiere recuperar esos archivos antes
de reintentar.

El cambio se bloquea durante una grabación o actualización de bouquets. Si
los archivos son inválidos o el estado es ambiguo, se avisa sin reemplazarlos.
Ante un error de escritura se intenta restaurar los originales. Si tampoco es
posible, conserve los archivos `.iptosat-swap-*` y consulte `/tmp/IPToSAT.log`;
contienen datos privados y pueden ser necesarios para recuperarlos. Un corte de
energía durante la operación requiere revisar esos archivos antes de reintentar.

## Asignación de canales

Al abrir una categoría de la suscripción, se buscan primero nombres equivalentes
ignorando mayúsculas, acentos y sufijos de calidad. Si el canal del receptor no
tiene número, también se muestran sus variantes numeradas para elegir entre
ellas. La asignación sigue siendo manual: compruebe el canal antes de pulsar OK.
Si no hay una coincidencia normalizada en la categoría, se consulta en segundo
plano la lista de canales en directo de todas las categorías. Esta consulta
depende del proveedor. Si falla, se avisa y se conserva la búsqueda anterior en
la categoría seleccionada; si no hay coincidencias se muestra su lista completa.
La tecla 2 sigue abriendo la categoría completa sin buscar.

## Grabación IPTV desde un canal enlazado

Con la versión compatible de Enigma2, REC sobre un DVB enlazado ofrece una
grabación IPTV. Instale ambas versiones y reinicie Enigma2. Confirme el
aviso: IPToSAT detiene el visionado, espera la salida del reproductor externo
(hasta diez segundos) y entrega la URL HTTP/HTTPS al grabador nativo ServiceMP3.
No se captura la salida de exteplayer3 ni se graba la señal DVB. Se conservan
el nombre, la descripción, el evento y los identificadores EPG del canal.
ServiceApp con reemplazo activo y ServiceHisilicon no se admiten.

El aviso de inicio de grabación depende también de Enigma2. Si todavía indica
que cambiar de canal detendrá la grabación, instale la versión compatible de
Enigma2 y de IPToSAT y reinicie Enigma2 para cargar ambas actualizaciones.

El traspaso libera la conexión de reproducción antes de solicitar la de
grabación. Con una sola conexión, se protege la grabación: IPToSAT no arranca
su player y bloquea el visionado de los DVB enlazados y de streams identificados
como parte de la suscripción. Puede seleccionar un canal DVB libre sin
interrumpirla. Una grabación DVB ajena a la suscripción no impide iniciar esta.
El límite de una conexión no se impone cuando los datos de suscripción indican
que admite varias; no se calcula un cupo exacto para suscripciones múltiples.
No se garantiza que un proveedor libere inmediatamente su conexión ni que su
formato sea grabable por el backend nativo.

También se pueden guardar temporizadores locales desde TimerEntry o la EPG
para los DVB enlazados. El temporizador conserva la referencia DVB, su EPG y
los datos del programa; al preparar cada grabación se resuelve la URL vigente.
La comprobación de conflictos simula la referencia IPTV sin abrir el stream.
Los temporizadores IPTV de la suscripción reciben la misma protección de una
conexión. Los DVB no enlazados y los temporizadores de solo zap no se convierten.
La conversión de DVB enlazado a IPTV no se admite en temporizadores remotos.

Con una conexión, la grabación programada tiene prioridad sobre el visionado:
se detiene automáticamente el player al preparar el temporizador, sin pedir
confirmación, también en standby. Si está viendo un DVB libre no se detiene.
La preparación puede comenzar antes de la hora nominal de inicio, según el
margen habitual de Enigma2. Si ya hay otra grabación de esa suscripción, se
conserva la existente y se omite la nueva con aviso y registro. Los temporizadores
consecutivos esperan a que se libere la conexión anterior. En modo
«zap + grabación» con una conexión se prioriza grabar, sin iniciar el visionado
ni despertar el receptor para verlo.

La duración, la hora de fin y la parada se gestionan desde el menú REC habitual.
Al acabar, cancelar o fallar no se reanuda el visionado automáticamente:
seleccione de nuevo un canal. Si el proceso externo no termina, no se abre
la conexión de grabación ni se intenta grabar DVB como alternativa.
Para verificar la grabación en el receptor, grabe un minuto y compruebe
que el archivo contiene audio y vídeo reproducibles, no solo que aparece el
indicador REC. La grabación inmediata ya se ha comprobado en receptor con audio
y vídeo; la extensión a temporizadores requiere comprobar también un inicio
programado despierto y otro en standby.

Al pasar del reproductor externo a ServiceMP3 o a un archivo local, el plugin
solicita su cierre normal y espera su salida real antes de iniciar la nueva
reproducción. Esto incluye los streams ServiceMP3, las grabaciones `.stream`
y los archivos `.ts`/`.trp` del backend DVB, también los `.ts` cifrados.
No se retrasa el zap a DVB en directo. Así se evita que el cierre tardío del
player interfiera con los decodificadores de la nueva reproducción.
Si no termina en diez segundos, se cancela ese inicio y se avisa; si cambia
de servicio, no se reanuda el archivo anterior. Con ambas versiones
actualizadas, MoviePlayer ya no necesita forzar el cierre del player.

Las pruebas de traspaso pueden ejecutarse sin receptor con
`python -B -m unittest discover -s tests -p test_instant_recording.py -v`.
Comprueban la espera de salida, cancelaciones, errores, temporizadores,
prioridades y protección de la suscripción con dobles del reproductor y de
Navigation, sin abrir conexiones.

## Selección de categorías

En los ajustes, elija directo, VOD, series o «Mis categorías» y abra la
edición de categorías. El catálogo se consulta al proveedor al abrir el editor.
Todas las categorías empiezan incluidas: pulse OK para marcar únicamente las
que desea excluir. Las marcas se guardan por suscripción y también se
mantienen si una categoría desaparece temporalmente del catálogo.

«Mis categorías» reúne las categorías disponibles de los tres tipos, excepto
las marcadas. Las categorías con el mismo nombre en distintos tipos comparten
la marca, ya que el grupo de la lista M3U no permite distinguirlas. Al salir,
actualice los bouquets: los excluidos se retiran de la lista, pero el bouquet
general sigue conteniendo todos los servicios. Las actualizaciones automáticas
usan el último catálogo consultado; abra de nuevo el editor para incorporar
categorías nuevas del proveedor.
Mientras una actualización manual o programada siga activa, espere a que
termine antes de cambiar el tipo o editar las categorías.

En el editor, el botón verde guarda una copia de las exclusiones en un
dispositivo de almacenamiento local y el azul la restaura para la misma
suscripción. La selección nueva empieza sin marcas y no importa la selección
antigua. Las marcas para carátulas VOD se gestionan por separado.

## Carátulas VOD con XtraEvent

En OpenSPA, la opción de marcar bouquets VOD está oculta mientras no exista
una integración compatible con su versión de XtraEvent. Las marcas guardadas
no se eliminan.

Instale las versiones compatibles de IPToSAT y XtraEvent y reinicie Enigma2.
En IPToSAT, abra «Marcar bouquets de películas VOD» y marque con OK solo las
categorías que contienen películas. Salga y actualice los bouquets para guardar
la asociación entre cada servicio y el `tvg-logo` de la lista del proveedor.
Las marcas son independientes para cada suscripción. Después, en la
configuración de XtraEvent, active «Carátulas VOD de IPToSAT» y configure su
ubicación de almacenamiento. La skin debe usar `xtraPoster` con
`session.Event_Now` en la InfoBar.

La reproducción sigue usando la referencia existente. La imagen se descarga
en segundo plano desde la dirección proporcionada por el proveedor y se guarda
en la carpeta de XtraEvent. Si una entrada no trae imagen válida, no se muestra
una carátula alternativa. Tras cambiar las categorías marcadas, regenere los
bouquets; sin el `tvg-logo` del proveedor no se realiza ninguna búsqueda por
título. Las direcciones con redirección no se admiten en esta primera versión.
Para limitar el uso de memoria, solo se descarga una carátula VOD a la vez y
se rechazan imágenes de más de 5 MiB o 4 millones de píxeles.

El índice `/etc/enigma2/iptosat_vod_posters.json` contiene las direcciones de
las imágenes, que podrían incluir datos privados del proveedor: no lo comparta.
Si el mismo servicio aparece también en un bouquet no marcado, se identifica
por su dirección de reproducción y utilizará igualmente su carátula.

En Enigma2 y OctEtFHD compatibles, los servicios de categorías marcadas
muestran en la InfoBar el tiempo y progreso del VOD si el reproductor conoce
su duración. Las teclas dedicadas de avance y retroceso realizan saltos con
el intervalo corto configurado para la búsqueda; las teclas numéricas siguen
sirviendo para cambiar de canal. La disponibilidad de saltos depende del
reproductor y del servidor. Actualice tanto Enigma2 como la skin para utilizar
esta función.

## Actualización del catálogo de listas

El botón amarillo actualiza en segundo plano el catálogo de Jungle, Sorys y
GioppyGio, mostrando sus variantes y fechas. Sorys sigue procediendo del
repositorio ChannelLists; Vuplusmania permanece deshabilitado. Si falla alguna
fuente se conserva el catálogo anterior. Los enlaces de GioppyGio cambian al
actualizar sus listas: si una descarga ya no existe, actualice el catálogo.
Cada variante Sorys muestra la fecha de su propio archivo `actualizacion`;
si falta, se muestra sin fecha en lugar de utilizar la de otra variante.

El botón verde instala la lista seleccionada y reinicia Enigma2. Se comprueba
la descarga antes de reemplazar las listas y se conservan los XML existentes
en `/etc/enigma2` y `/etc/tuxbox`; el `satellites.xml` incluido en las listas
no se instala. La actualización de XML sigue siendo independiente mediante
MENU. Antes de instalar conviene guardar una copia de la lista actual.
Si falla la instalación se intenta restaurar la anterior; si el aviso indica
un directorio `.iptosat-list-recovery-*`, consérvelo para recuperarla. Un
corte de energía durante la instalación requiere revisar esos archivos antes
de reintentar.

## EPG IPTV y DVB

Los canales TDT y autonómicos identificados en la lista IPTV pueden utilizar
referencias EPG IPTV propias cuando no se ha seleccionado una referencia DVB.
Así la guía IPTV no sustituye la EPG DVB de la TDT, que puede variar según la
zona. Los canales de Movistar disponibles por satélite deben mantener su
referencia DVB y no añadirse al mapa de EPG IPTV. Cuando el nombre IPTV de
Movistar coincide con una entrada de `iptosatreferences`, se reutiliza su clave
EPG DVB incluso para variantes SD, siempre que el nombre del servicio DVB
coincida; también se aplica a otros canales con referencia de satélite. Los
prefijos `MOVISTAR`, `MOVISTAR+`, `MOVISTAR PLUS` y `M+` se comparan como equivalentes; se
mantienen los números de canal y se prioriza la calidad HD o SD solicitada.
Si hay varias referencias posibles para la misma calidad o el nombre del
servicio DVB no coincide, no se asigna una referencia por suposición. Es
necesario tener el servicio DVB en la lista y disponer de su guía. Las
variantes `MOVISTAR POPUP 1` y `MOVISTAR POPUP 2` también se reconocen
para la guía IPTV, igual que las variantes con prefijo `M+`.

Los canales AMC, AMC Break, AMC Crime y AMC Selekt usan sus referencias IPTV
propias. Los nombres se comparan sin espacios ni sufijo de calidad; otros
canales de AMC no reciben automáticamente la guía de AMC.

Las referencias IPTV adicionales cubren canales de ES1 y Rakuten España,
incluidas variantes diferenciadas de Iberalia, OneToro y Pop Up 1 y 2. Un
nombre sin número como `M+ PopUP` no permite distinguir los dos últimos y se
deja sin asignación en lugar de escoger una guía potencialmente incorrecta.

Para LaLiga, DAZN LaLiga, LaLiga TV Bar, Hypermotion, Primera Federación y
Liga de Campeones se
usan fuentes ES1 con referencias IPTV independientes cuando no se ha encontrado
una referencia DVB coincidente. Se reconocen los sufijos Satélite, Fibra y
Orange sin confundir los canales numerados; una variante desconocida no se
asigna por aproximación. La EPG DVB real no se modifica. Las guías y los eventos
disponibles dependen de EPGShare; algunos canales pueden aparecer sin eventos.
Al regenerar los bouquets se añaden las entradas deportivas que falten al mapa
de EPGImport instalado, conservando el resto de sus entradas.

Tras actualizar el plugin y el mapa de EPGImport instalado, hay que regenerar
los bouquets IPTV para aplicar las referencias nuevas.

## TDT Channels (La Quay)

La opción «TDT Channels (La Quay)» está desactivada por defecto. Al activarla,
IPToSAT descarga en segundo plano la lista oficial de TDTChannels y crea un
bouquet independiente de la suscripción. Se revisa al arrancar y, mientras
Enigma2 esté funcionando, cada 24 horas. Si falla la descarga se conserva la
versión anterior y se vuelve a intentar. Al desactivarla se retiran únicamente
el bouquet y los archivos de EPG creados por IPToSAT. Los eventos ya importados
permanecen en la caché hasta que caduquen: no se borra la guía de otros canales.
La comprobación de referencias ocupadas también se ejecuta en segundo plano
para no bloquear la interfaz al recorrer listas y mapas EPG grandes.

Para obtener programación, instale EPGImport y seleccione la fuente
«TDT Channels (La Quay) - IPToSAT» en su pantalla de fuentes. Ejecute una
importación o prográmela desde EPGImport; IPToSAT no modifica su selección ni
inicia una importación adicional. Sin EPGImport el bouquet sigue disponible.
La guía procede del XMLTV oficial de TDTChannels. IPToSAT prepara diariamente
una copia local con identificadores propios para evitar cruces con los mapas
personalizados de EPGImport; solo se asigna a entradas con `tvg-id` coincidente.
Si falla la descarga de la guía, se conserva la copia anterior cuando existe y
se vuelve a intentar. No todos los canales tienen programación disponible.
Algunas emisiones pueden estar geobloqueadas o dejar de funcionar por cambios
del emisor. Se conservan las alternativas y las cabeceras indicadas por la
lista oficial para los reproductores compatibles.

## Atresmedia: directos oficiales

La opción «Atresmedia - directos oficiales» está desactivada por defecto y
funciona sin suscripción IPTV. Al activarla y guardar los ajustes se crea
`userbouquet.iptosat_atresmedia.tv`, con Antena 3, laSexta, Neox, Nova, Mega y
Atreseries. Es independiente de TDTChannels, de su guía y de los bouquets de
la suscripción.

La programación utiliza la fuente EPGShare ES1 ya existente de IPToSAT en
EPGImport. El archivo `iptosat.channels.xml` contiene un bloque identificado
como «Atresmedia / Atresplayer - directos oficiales», con las seis referencias
estables y sin enlaces temporales. Se conservan las referencias anteriores
para los otros bouquets. Al activar Atresmedia, IPToSAT prepara
automáticamente el mapa y la fuente si EPGImport está instalado, sin
credenciales, bouquets de pago, archivos de Rytec ni requisitos de idioma.
Si el mapa ya existe, solo añade las referencias Atresmedia que falten,
conservando las demás entradas, los identificadores personalizados y la fuente
existente. Espera si hay una importación en curso y repone los archivos
ausentes también en las siguientes renovaciones. Seleccione «IPToSAT EPG →
epgshare01-Spain» en EPGImport y ejecute o programe una importación.
No se cambia su selección ni su programación de EPGImport.
La renovación de los enlaces no requiere modificar el mapa EPG ni volver
a importar por ese motivo.
No se añade otra fuente ni se modifica la guía de TDTChannels.

Los enlaces se obtienen de la API oficial de Atresplayer, con comprobación
HTTPS y del formato HLS. Se revisan al arrancar Enigma2 y se renuevan en
segundo plano como máximo cada hora, o antes si su caducidad lo exige, con
un margen de diez minutos. El reloj del receptor debe estar bien ajustado.
Las referencias de identificación de los canales no cambian al renovar las
direcciones. No se inicia un proxy, no se modifica Enigma2 ni se programa un
despertar desde deep standby.

La renovación no detiene ni vuelve a sintonizar el servicio actual. Sin
embargo, una reproducción ya abierta conserva su enlace: si caduca durante
una sesión muy larga puede ser necesario volver a seleccionar el canal.
Los temporizadores o favoritos que hayan copiado una dirección antigua no
se actualizan; no se garantiza la grabación programada con esos enlaces.

Si falla cualquiera de los seis canales se conserva el bouquet anterior y
se muestra el error, registrado también en `/tmp/IPToSAT.log`; se reintenta
a los quince minutos. Conservarlo no prolonga la validez de sus enlaces.
No se eluden registros, restricciones geográficas ni protecciones del emisor.
Si cambia el formato oficial del enlace firmado, se informa del error en
lugar de adivinar su caducidad.
Al desactivar la opción se retira únicamente el bouquet administrado por
esta función y su entrada en la lista de favoritos. El mapa y la fuente
EPGShare se conservan porque son compartidos con otros bouquets de IPToSAT.

## Actualización automática y apagado

Si el receptor despierta por el temporizador de IPToSAT y está configurado
para volver a deep standby, espera a que termine la importación EPG (hasta
dos horas). El apagado se cancela si se usa el mando, cambia el estado de
standby, se está usando timeshift o hay actividad que impida apagar. Un búfer
automático de timeshift que no se esté usando no impide el apagado por sí solo.
Los motivos se registran en
`/tmp/IPToSAT.log`.
