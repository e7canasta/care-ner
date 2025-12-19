El texto presenta un documento de **requisitos detallado** para el desarrollo de la **API de Backoffice de NER** (Named Entity Recognition), un sistema de gestión de anotaciones que opera bajo una filosofía **"file-native" sin base de datos** y es compatible con Git. El sistema funciona como un "bibliotecario" para almacenar y versionar anotaciones de diversas fuentes (manuales, ML, consenso), usando el sistema de archivos como **fuente única de verdad**. Se definen exhaustivamente los requisitos funcionales a través de **historias de usuario** y **criterios de aceptación**, cubriendo la gestión de proyectos y clases de entidades, el manejo de *datasets* de oraciones de manera *append-only*, la creación y versionado inmutable de anotaciones, y la exportación de datos a formatos como SpaCy. Además, se establecen requisitos para la **portabilidad**, la **integridad de los datos** (usando formato JSONL) y la consistencia de los *endpoints* REST.


¿Cómo garantiza la arquitectura file-native la consistencia, portabilidad y el versionamiento automático de las anotaciones NER?

La arquitectura _file-native_ (sin base de datos) del NER Backoffice API garantiza la consistencia, la portabilidad y el versionamiento automático de las anotaciones NER a través de la gestión estricta de archivos inmutables y el uso del sistema de archivos como fuente de verdad única.

Aquí se detalla cómo se logran estos tres pilares:

### Consistencia (Integridad de Datos)

El sistema asegura la consistencia de los datos mediante validaciones rigurosas y la inmutabilidad de los archivos que sirven como base del corpus:

1. **Fuente de Verdad Única:** El sistema de archivos es utilizado como la **fuente de verdad única** para el almacenamiento y la gestión de las anotaciones. Los metadatos son almacenados dentro de los propios _headers_ JSONL de forma auto-contenida.
2. **Validación de Formato y Contenido:** El sistema almacena las anotaciones en formato **JSON Lines (JSONL)**. Durante el procesamiento, el API debe validar cada línea contra el esquema definido y validar la estructura del objeto de metadatos (`_meta`) en los _headers_.
3. **Validación de Anotaciones:** Al agregar una entidad a una anotación, el NER_API debe validar que los _offsets_ (desplazamientos) de caracteres sean **válidos para el texto de la oración**.
4. **Estabilidad del Corpus:** Los _datasets_ se gestionan en modo **append-only** (solo añadir). Esto garantiza la estabilidad de los índices de línea, los cuales son referenciados por las anotaciones. Una vez que un _dataset_ pasa a estado _frozen_ (congelado), se previene cualquier modificación a su contenido.

### Portabilidad (Movilidad y Git-Friendly)

La arquitectura está diseñada para ser intrínsecamente portable y compatible con sistemas de control de versiones como Git, ya que está diseñada para ser **git-friendly** y **auto-contenida**.

1. **Ausencia de Dependencias Externas:** El sistema utiliza **rutas relativas** en la creación de cualquier archivo, lo cual evita dependencias externas.
2. **Facilidad de Respaldo y Restauración:** La portabilidad permite **copiar el directorio completo** del proyecto como un _backup_ funcional. Al restaurar desde ese respaldo, el sistema debe funcionar inmediatamente sin necesidad de configuración adicional.
3. **Metadatos Auto-Contenidos:** Los metadatos se almacenan utilizando **headers JSONL auto-contenidos** dentro de los archivos de anotación. Esto significa que toda la información esencial viaja con los datos mismos, permitiendo que el _Manifest_ (registro de metadatos) pueda ser reconstruido si es necesario, regenerando los metadatos desde los _headers_ JSONL como fuente de verdad.

### Versionamiento Automático (Inmutabilidad y Trazabilidad)

El versionamiento se gestiona automáticamente para preservar el historial y permitir la comparación entre diferentes fuentes y momentos de anotación.

1. **Creación de Versión Inmutable:** Cuando se finaliza un borrador (_draft_), el sistema automáticamente **crea una versión inmutable** de las anotaciones. Esta nueva versión incluye un _timestamp_ y metadatos completos. Una vez creada la versión inmutable, el archivo _draft_ temporal es eliminado.
2. **Uso de Symlinks para Versión "Latest":** Al crear una nueva versión, el NER_API **actualiza un _symlink_** (enlace simbólico) llamado "latest" para que apunte a la versión más reciente. Esto permite acceder a la versión actual de forma sencilla.
3. **Registro de Versiones:** El sistema mantiene un **Manifest** que indexa las versiones disponibles y sus fuentes de origen (manual, ML, consenso, etc.). Los usuarios pueden listar todas las versiones disponibles con sus metadatos y estados.

La arquitectura _file-native_ actúa como una serie de cajas de seguridad inmutables (las versiones), indexadas por una tarjeta de catálogo (el Manifest) que puede regenerarse completamente a partir de la información inscrita en cada caja, asegurando que la integridad de los datos no dependa de un sistema centralizado externo.

---

Quiero obtener más información sobre estas fuentes con la guía de aprendizaje


¡Excelente! Me alegra que quieras profundizar en el documento de requisitos.

Estos requisitos definen con precisión cómo el sistema **NER Backoffice API** logra su filosofía _file-native_ y cómo actúa como un "bibliotecario" para almacenar y versionar anotaciones.

Podemos explorar los requerimientos clave en tres áreas principales que definen el funcionamiento del sistema:

1. **Estructura del Proyecto:** Cómo se definen los proyectos y las clases de entidades.
2. **Gestión de Datos:** El manejo del corpus (_Datasets_) en modo _append-only_ y la creación de anotaciones (_drafts_).
3. **Integridad y Movilidad:** Los mecanismos de versionamiento automático, portabilidad (_git-friendly_) y validación de datos.

¿Le parece bien que empecemos por cómo se estructuran los **Proyectos y las Clases de Entidades**?


---
¿Qué hace el sistema NER_API?

El sistema **NER Backoffice API** es un sistema de almacenamiento y gestión de anotaciones para _Named Entity Recognition_ (NER).

Su función principal es actuar como un **"bibliotecario"** que almacena, versiona y recupera anotaciones provenientes de múltiples fuentes (como manuales, de Machine Learning, o de consenso).

Dada su filosofía _file-native_, utiliza el **sistema de archivos como fuente de verdad única**, buscando ser portable, auto-contenido y compatible con sistemas de control de versiones como Git (_git-friendly_).

Si desea, podemos enfocarnos en la **Estructura del Proyecto**, para ver cómo define las clases de entidades y organiza los datos.


---

cómo se estructuran los Proyectos y las Clases de Entidades?


La estructuración de los **Proyectos** y las **Clases de Entidades** dentro del NER Backoffice API es fundamental, ya que el proyecto sirve como el agregado raíz y las clases definen la taxonomía para las anotaciones.

A continuación, se detalla cómo se definen y gestionan estos elementos según los requisitos de la arquitectura _file-native_:

### 1. Definición y Estructura del Proyecto

Un **Proyecto** es el agregado raíz que organiza el trabajo de anotación. En esencia, es el contenedor principal del sistema.

- **Contenido del Proyecto:** El proyecto contiene metadatos esenciales, las definiciones de las clases de entidades (taxonomía) y referencias a los _datasets_ (corpus de oraciones).
- **Estructura _File-Native_**: Cuando un usuario crea un proyecto, el **NER_API DEBE** generar un **directorio de proyecto con una estructura _file-native_**. Esta estructura es crucial para mantener la filosofía del sistema, que utiliza el sistema de archivos como la única fuente de verdad.

### 2. Definición y Validación de las Clases de Entidades (EntityClass)

Las **Clases de Entidades** (`EntityClass`) son la columna vertebral de la categorización de NER.

- **Definición:** Una `EntityClass` es la definición del tipo de entidad, que incluye su código, su etiqueta y su color.
- **Validación Estricta:** Cuando se especifican las clases de entidades, el **NER_API DEBE** validar que cada clase tenga un **código único y una etiqueta válida**. Esto garantiza la integridad y la coherencia de la taxonomía utilizada a lo largo del proyecto.
- **Propósito:** Al permitir la creación de proyectos de anotación NER con clases de entidades personalizadas, el sistema permite organizar y categorizar el trabajo de anotación según las necesidades específicas de los desarrolladores de Machine Learning (ML).

### 3. Reglas de Modificación Basadas en el Estado del Proyecto

La gestión y mutabilidad de las clases de entidades están estrictamente controladas por el estado actual del proyecto, lo cual es un mecanismo clave para garantizar la consistencia de los datos.

El NER_API define tres estados principales con reglas de modificación específicas:

|Estado del Proyecto|Reglas de Modificación para Clases de Entidades|Propósito|
|:--|:--|:--|
|**Draft** (Borrador)|El **NER_API DEBE** permitir **agregar, editar y eliminar** clases de entidades.|Permite la fase de diseño y experimentación de la taxonomía antes de que las anotaciones comiencen a depender de ella.|
|**Active** (Activo)|El **NER_API DEBE** permitir **solo agregar nuevas** clases de entidades.|Garantiza que las entidades ya definidas y usadas en las anotaciones no sean eliminadas o modificadas, manteniendo la consistencia de los datos ya generados, mientras que permite la expansión de la taxonomía.|
|**Archived** (Archivado)|El **NER_API DEBE** **prevenir cualquier modificación** a las clases de entidades.|Sella la taxonomía del proyecto de forma permanente, asegurando la inmutabilidad de los datos históricos.|

Para entenderlo mejor, considere que el **Proyecto** actúa como la **Constitución de un país**. Mientras la Constitución está en estado **Borrador**, se pueden añadir, cambiar o eliminar artículos (Clases de Entidades). Una vez que la Constitución se declara **Activa**, se pueden añadir enmiendas (nuevas clases), pero los artículos fundacionales ya no se pueden reescribir ni borrar para proteger la estabilidad legal. Finalmente, si el proyecto es **Archivado**, la Constitución se sella y no se permite ninguna alteración.



¿Qué crea la finalización de un draft?


La finalización de un borrador (_draft_) es un proceso clave en el flujo de trabajo del NER Backoffice API, ya que transforma el trabajo temporal en un registro histórico y permanente.

Cuando un borrador se finaliza:

1. **Se crea una versión inmutable:** El **NER_API DEBE** crear automáticamente una **versión inmutable** de las anotaciones, la cual incluye un _timestamp_ y metadatos completos. Esta versión inmutable, llamada `AnnotationVersion`, es una colección versionada de anotaciones provenientes de una fuente específica.
2. **Se elimina el archivo _draft_ temporal:** Una vez que se ha creado la versión inmutable y permanente, el **archivo _draft_ temporal es eliminado** por el NER_API.
3. **Se actualiza el enlace simbólico "latest":** Si se trata de una nueva versión, el **NER_API DEBE** **actualizar el _symlink_** (enlace simbólico) llamado "latest" para que apunte a la versión más reciente que acaba de ser creada.

El sistema que almacena las oraciones es el **Dataset**.

Un **Dataset** es una **colección de oraciones (corpus)** que se almacenan como **texto plano UTF-8** con una oración por línea.

El sistema de la API, el NER Backoffice API, gestiona estos _datasets_ bajo un requisito estricto de **modo _append-only_**, lo que significa que cuando se agregan nuevas oraciones a un _dataset_, estas se **anexan al final del archivo sin modificar las líneas existentes**. Esto es fundamental para mantener la **estabilidad de los índices de línea**, que son referenciados posteriormente por las anotaciones.


La versión que utiliza **metadatos completos** es la **versión inmutable** de las anotaciones.

Específicamente, cuando un borrador (_draft_) es finalizado, el NER Backoffice API debe crear una **versión inmutable** (_AnnotationVersion_) que incluye un _timestamp_ y **metadatos completos**.

Esta `AnnotationVersion` es una colección versionada de anotaciones provenientes de una fuente específica, y contiene toda la información necesaria para el registro de versiones en el _Manifest_.