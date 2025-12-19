# Manual de Referencia de la API REST del NER Backoffice

Bienvenido a la API del NER Backoffice. Este documento es su guía definitiva para integrar sus aplicaciones con nuestro sistema de gestión de anotaciones para Reconocimiento de Entidades Nombradas (NER). La API ha sido diseñada bajo una filosofía _file-native_, sin base de datos y totalmente compatible con Git, actuando como un "bibliotecario" que organiza, versiona y recupera datos de anotación de manera eficiente. El objetivo de este manual es proporcionarle la claridad y las herramientas necesarias para lograr una integración rápida, robusta y exitosa.

--------------------------------------------------------------------------------

## 1. Principios de Diseño Fundamentales

Comprender los principios de diseño de esta API es clave para utilizarla de manera efectiva. Conocer la filosofía subyacente —el "porqué" detrás de su arquitectura— le permitirá no solo interactuar con los endpoints de forma predecible, sino también aprovechar al máximo las características únicas del sistema, como su portabilidad y su robusto sistema de versionado.

- **Filosofía File-Native** El sistema de archivos es la fuente única y autoritativa de la verdad. No existe una base de datos tradicional. Toda la información, desde los metadatos del proyecto hasta cada anotación individual, se almacena en una estructura de directorios y archivos bien definida. Esto garantiza una simplicidad operativa máxima, facilidad para realizar copias de seguridad y una transparencia total de los datos.
- **Portabilidad y compatibilidad con Git** Toda la estructura de un proyecto es autocontenida y utiliza rutas relativas. Esto significa que un proyecto completo puede ser copiado, movido, compartido o enviado a un repositorio de Git sin necesidad de configuración adicional ni dependencias externas. Es tan simple como copiar un directorio.
- **Metadatos Autocontenidos (Headers JSONL)** Cada archivo de anotaciones en formato JSONL comienza con un _header_ de metadatos (`_meta`) que lo describe completamente. Esto hace que cada archivo sea independiente y autodocumentado. Esta capacidad de reconstruir el `manifest.json` en cualquier momento a partir de los headers de los archivos de datos (`Requirement 7.5`) refuerza que los datos en sí mismos, y no un índice secundario, son la fuente única y definitiva de la verdad.
- **Inmutabilidad y Versionado** Una vez que una versión de anotaciones es creada (es decir, "finalizada"), se vuelve inmutable. No puede ser modificada. Cualquier cambio requiere la creación de una nueva versión, que se almacena como un archivo con un _timestamp_. Para facilitar el acceso a la versión más reciente, el sistema mantiene un enlace simbólico (`symlink`) llamado `latest` que siempre apunta al archivo de la última versión finalizada.
- **Consistencia de Datos (Append-Only)** Los datasets de oraciones son de solo adición (_append-only_). Las nuevas oraciones solo pueden ser añadidas al final del archivo del dataset. Este principio es crucial para mantener la estabilidad de los índices de línea, que son la referencia utilizada por las anotaciones para vincularse a una oración específica. Este principio es tan crucial que se refleja en el ciclo de vida de un dataset, que existe en un estado `mutable` (permitiendo adiciones) y puede ser transicionado a un estado `frozen` para garantizar la inmutabilidad total de los índices de línea.

Esta filosofía file-native dicta directamente la estructura de nuestros objetos de datos principales—`Project`, `Dataset` y `AnnotationVersion`—que definiremos a continuación.

--------------------------------------------------------------------------------

## 2. Conceptos Clave (Glosario)

Para utilizar la API de manera efectiva, es esencial comprender la terminología y la estructura de los datos que maneja. Esta sección define las entidades centrales que encontrará en toda la documentación y en las respuestas de la API.

|   |   |
|---|---|
|Término|Descripción|
|**Project**|El agregado raíz que contiene todos los elementos de un esfuerzo de anotación: metadatos, clases de entidades y **referencias a los datasets** que le pertenecen. Es la unidad principal de organización.|
|**Dataset**|Una colección de oraciones en formato de texto plano, donde cada oración ocupa una línea. Representa el corpus de texto que será anotado.|
|**Annotation**|Un registro individual que asocia una o más entidades (con sus etiquetas y offsets de caracteres) con un fragmento de texto específico, generalmente una oración de un `Dataset`.|
|**AnnotationVersion**|Una colección inmutable y versionada de anotaciones provenientes de una fuente específica. Cada versión tiene un _timestamp_ único que la identifica.|
|**EntityClass**|La definición de un tipo de entidad que puede ser reconocida. Incluye un código único (p. ej., `PER`), una etiqueta legible por humanos (p. ej., "Persona") y un color para visualización.|
|**Source**|Representa el origen de un conjunto de anotaciones. Ejemplos comunes incluyen `manual` para anotaciones humanas, `spacy-base` para un modelo de ML, o `consensus` para una versión consolidada.|
|**JSONL**|El formato "JSON Lines". Es un archivo de texto donde cada línea es un objeto JSON válido e independiente, lo que facilita el procesamiento de grandes volúmenes de datos.|
|**Manifest**|Un archivo de registro (`manifest.json`) que actúa como un índice de metadatos. Cataloga todas las `AnnotationVersion` y `Source` disponibles dentro de un proyecto.|

Con estos conceptos claros, podemos proceder a las reglas generales que rigen la interacción con la API.

--------------------------------------------------------------------------------

## 3. Convenciones Generales de la API

Para garantizar una experiencia de desarrollo predecible y consistente, la API REST del NER Backoffice se adhiere a un conjunto de convenciones universales. Esta sección detalla las reglas que se aplican a todos los endpoints, incluyendo el formato de los datos, el uso de códigos de estado HTTP y el manejo de la paginación.

### Formato de Solicitud y Respuesta

- Todas las respuestas de la API, tanto exitosas como de error, se devuelven en formato **JSON**.
- Los cuerpos de las solicitudes que envían datos (como en los métodos `POST` o `PUT`) deben estar en formato JSON y deben incluir la cabecera `Content-Type: application/json`.

### Códigos de Estado HTTP

La API utiliza los códigos de estado HTTP estándar para comunicar el resultado de una solicitud:

- `**200 OK**`: La solicitud se completó con éxito. Se utiliza para operaciones `GET` que devuelven datos.
- `**201 Created**`: El recurso fue creado exitosamente. Se utiliza después de una operación `POST` que resulta en la creación de un nuevo objeto (p. ej., un proyecto o un dataset).
- `**400 Bad Request**`: La solicitud no pudo ser procesada debido a un error del cliente, como datos malformados, parámetros faltantes o errores de validación de negocio.
- `**404 Not Found**`: El recurso solicitado no existe.
- `**500 Internal Server Error**`: Ocurrió un error inesperado en el servidor. Estos errores deben ser reportados.

### Paginación

Los endpoints que pueden devolver listas grandes de elementos (como las oraciones de un dataset o un listado de anotaciones) soportan paginación para gestionar el volumen de datos. La paginación se controla mediante los siguientes parámetros de consulta:

- `limit`: El número máximo de ítems a devolver por página.
- `offset`: El índice del ítem desde el cual comenzar a devolver resultados, permitiendo navegar entre páginas.

Además de los códigos de estado, la API proporciona mensajes de error estructurados para facilitar la depuración de cualquier problema que pueda surgir.

--------------------------------------------------------------------------------

## 4. Manejo de Errores

Nuestra estrategia de manejo de errores está diseñada para ser lo más descriptiva posible. Cuando una solicitud falla (resultando en un código de estado `4xx` o `5xx`), la API no solo devuelve el código HTTP apropiado, sino que también responde con un cuerpo en formato JSON que contiene detalles específicos sobre el problema. Esto le ayuda a diagnosticar y solucionar errores de manera rápida y eficiente.

A continuación se muestra un ejemplo de la estructura de una respuesta de error:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "El código de la clase de entidad ya existe.",
    "details": {
      "field": "entity_classes.0.code",
      "value": "LOC"
    }
  }
}
```

La estructura del objeto de error se compone de los siguientes campos:

|   |   |
|---|---|
|Campo|Descripción|
|`code`|Un identificador único y programático para el tipo de error (p. ej., `VALIDATION_ERROR`, `RESOURCE_NOT_FOUND`).|
|`message`|Una descripción legible por humanos del error que ocurrió.|
|`details`|Un objeto opcional que contiene información contextual adicional, como el campo específico que causó el error de validación y el valor que fue rechazado.|

Conocer esta estructura le permitirá construir una lógica de manejo de errores robusta en su aplicación. Los errores específicos posibles para cada operación se detallan en la siguiente referencia de endpoints.

--------------------------------------------------------------------------------

## 5. Referencia de Endpoints

Esta sección es el núcleo del manual y proporciona una descripción detallada de cada endpoint disponible en la API. Los endpoints están agrupados por el tipo de recurso que gestionan (Proyectos, Datasets, Anotaciones). Para cada uno, se especifica el método HTTP, la ruta, los parámetros esperados y ejemplos de cuerpos de solicitud y respuesta.

### 5.1. Recursos de Proyecto

Estos endpoints son la base para organizar todo el trabajo de anotación. Permiten crear y gestionar los proyectos, que actúan como contenedores para los datasets y las clases de entidades.

#### **Crear un Proyecto**

- **Método y Ruta:** `POST /projects`
- **Descripción:** Crea un nuevo proyecto de anotación. Esta operación genera la estructura de directorios necesaria en el sistema de archivos y almacena los metadatos iniciales del proyecto, incluyendo su nombre, descripción y el conjunto inicial de clases de entidades.
- **Cuerpo de la Solicitud:**
- **Respuesta Exitosa (201 Created):**
- **Posibles Errores:** `400 Bad Request` si los códigos de las clases de entidades no son únicos o si faltan campos obligatorios.

#### **Listar Proyectos**

- **Método y Ruta:** `GET /projects`
- **Descripción:** Devuelve una lista resumida de todos los proyectos disponibles en el sistema.
- **Respuesta Exitosa (200 OK):**

#### **Gestionar Clases de Entidades**

- **Método y Ruta:** `POST /projects/{project_id}/entity-classes`
- **Descripción:** Agrega nuevas clases de entidades a un proyecto existente. Esta operación respeta el estado del proyecto: solo se pueden agregar nuevas clases si el proyecto está en estado `draft` o `active`.
- **Cuerpo de la Solicitud:**
- **Respuesta Exitosa (200 OK):** Devuelve el objeto del proyecto actualizado con la nueva lista de clases de entidades.

### 5.2. Recursos de Dataset

Estos endpoints se utilizan para gestionar las colecciones de oraciones (corpus) que servirán como base para el trabajo de anotación.

#### **Crear un Dataset**

- **Método y Ruta:** `POST /projects/{project_id}/datasets`
- **Descripción:** Crea un nuevo dataset dentro de un proyecto. Las oraciones proporcionadas se almacenan en un archivo de texto plano, una por línea, en formato UTF-8.
- **Cuerpo de la Solicitud:**
- **Respuesta Exitosa (201 Created):**

#### **Agregar Oraciones a un Dataset**

- **Método y Ruta:** `POST /projects/{project_id}/datasets/{dataset_name}/sentences`
- **Descripción:** Anexa nuevas oraciones al final de un archivo de dataset existente. Esta operación solo es permitida si el dataset se encuentra en estado `mutable`, para garantizar la integridad de los índices de línea referenciados por las anotaciones existentes.
- **Cuerpo de la Solicitud:**
- **Respuesta Exitosa (200 OK):**

### 5.3. Recursos de Anotación y Versionado

Estos endpoints son el corazón funcional de la API. Gestionan la creación, importación, versionado y consulta de las anotaciones de entidades para diversas fuentes.

#### **Importar Anotaciones o Crear un Draft**

- **Método y Ruta:** `POST /projects/{project_id}/datasets/{dataset_name}/annotations/{source_name}`
- **Descripción:** Este endpoint tiene un doble propósito. Si `{source_name}` es `manual`, crea un archivo _draft_ para iniciar un proceso de anotación manual. Si `{source_name}` es otro (p. ej., `spacy-v3-base`), importa un conjunto de anotaciones preexistentes (p. ej., de un modelo de ML) y crea directamente la primera versión.
- **Cuerpo de la Solicitud:** El cuerpo debe ser un archivo en formato JSONL, incluyendo una primera línea con el _header_ de metadatos (`_meta`).
- **Respuesta Exitosa (201 Created):**

#### **Actualizar un Draft de Anotación**

- **Método y Ruta:** `PUT /projects/{project_id}/datasets/{dataset_name}/annotations/{source_name}/draft`
- **Descripción:** Actualiza el contenido de un archivo de anotaciones en estado _draft_. Este endpoint está diseñado para ser llamado repetidamente por una aplicación cliente para guardar el progreso de un anotador. El sistema anexa o actualiza los registros en el archivo JSONL correspondiente.
- **Cuerpo de la Solicitud:** El cuerpo contiene el conjunto completo de anotaciones del _draft_ hasta el momento, en formato JSONL.
- **Respuesta Exitosa (200 OK):**

#### **Finalizar una Versión de Anotación**

- **Método y Ruta:** `POST /projects/{project_id}/datasets/{dataset_name}/annotations/{source_name}/finalize`
- **Descripción:** Convierte el _draft_ actual de una fuente de anotación en una versión inmutable y permanente. El sistema asigna un _timestamp_ único a la versión, la guarda en un archivo final y actualiza el enlace simbólico `latest` para que apunte a esta nueva versión.
- **Respuesta Exitosa (200 OK):** Devuelve los metadatos de la versión recién creada.

#### **Consultar Versiones de Anotación**

- **Método y Ruta:** `GET /projects/{project_id}/datasets/{dataset_name}/annotations/{source_name}/{version}`
- **Descripción:** Recupera el contenido completo de un archivo de anotaciones. El parámetro `{version}` puede ser un _timestamp_ específico (p. ej., `20231027113000`) o la palabra clave `latest` para obtener la versión finalizada más reciente de la fuente especificada.
- **Respuesta Exitosa (200 OK):** El cuerpo de la respuesta es el contenido del archivo en formato JSONL.

### 5.4. Recursos de Exportación

Esta sección describe las utilidades que proporciona la API para exportar los datos anotados a formatos estándar, facilitando su uso en otras herramientas, como el entrenamiento de modelos de Machine Learning.

#### **Exportar a formato SpaCy**

- **Método y Ruta:** `GET /projects/{project_id}/export/spacy`
- **Descripción:** Genera un archivo JSON compatible con el formato de datos de entrenamiento del popular framework de NLP, SpaCy. Permite especificar qué conjunto de datos, fuente y versión de anotación se desea exportar. De forma inteligente, el exportador solo incluirá las oraciones que contengan anotaciones, optimizando el archivo de salida para datasets con anotaciones dispersas (_sparse_).
- **Parámetros de Consulta:**
    - `dataset_name` (obligatorio): El nombre del dataset a exportar.
    - `source_name` (obligatorio): La fuente de anotaciones a utilizar (p. ej., `manual`).
    - `version` (opcional): El _timestamp_ de la versión a exportar. Si se omite, se utilizará la versión `latest`.
- **Respuesta Exitosa (200 OK):** Devuelve un array de JSON con el formato requerido por SpaCy.

Para ilustrar cómo se pueden combinar estos endpoints para realizar tareas completas, la siguiente sección presenta algunos flujos de trabajo prácticos.

--------------------------------------------------------------------------------

## 6. Flujos de Trabajo Comunes

En lugar de analizar los endpoints de forma aislada, esta sección muestra secuencias de llamadas a la API para lograr objetivos comunes. Esto le ayudará a comprender el ciclo de vida completo del uso del sistema y a visualizar cómo las diferentes operaciones se conectan entre sí.

1. **Crear un Proyecto y Realizar Anotación Manual**
    - **Objetivo:** Configurar un nuevo proyecto desde cero, añadir un dataset de oraciones y anotar manualmente algunas de ellas.
    - **Pasos:**
        1. `**POST /projects**`: Se establece la base del trabajo creando el proyecto, que funcionará como el contenedor principal para nuestras clases de entidades (`ORG`, `PER`) y los datos que anotaremos.
        2. `**POST /projects/{id}/datasets**`: Se carga el corpus de oraciones, creando un dataset que servirá como la fuente de texto a anotar.
        3. `**POST /projects/{id}/datasets/{name}/annotations/manual**`: Se inicializa el proceso de anotación creando un archivo _draft_ vacío para la fuente `manual`.
        4. **(Repetir)** `**PUT /projects/{id}/datasets/{name}/annotations/manual/draft**`: A medida que el anotador trabaja, la aplicación cliente guarda el progreso de forma iterativa enviando el estado actual del _draft_ a la API.
        5. `**POST /projects/{id}/datasets/{name}/annotations/manual/finalize**`: Una vez completada la tarea, se "sella" el trabajo creando una primera versión inmutable de las anotaciones, que queda registrada con un timestamp.
2. **Importar Resultados de un Modelo y Exportar para Re-entrenamiento**
    - **Objetivo:** Utilizar un modelo de ML existente para pre-anotar un dataset, comparar sus resultados con las anotaciones manuales y, finalmente, exportar las anotaciones manuales (consideradas como la "verdad fundamental") para re-entrenar una nueva versión del modelo.
    - **Pasos:**
        1. `**POST /projects/{id}/datasets/{name}/annotations/spacy-base**`: Se importan las predicciones del modelo como una fuente de anotación independiente, lo que permite un análisis comparativo sin alterar el trabajo manual.
        2. `**GET /projects/{id}/datasets/{name}/annotations/manual/latest**`: Se recuperan las anotaciones curadas por humanos para ser mostradas en la interfaz como la referencia de calidad.
        3. `**GET /projects/{id}/datasets/{name}/annotations/spacy-base/latest**`: Se obtienen las predicciones del modelo para visualizarlas en paralelo con las anotaciones manuales y evaluar su rendimiento.
        4. `**GET /projects/{id}/export/spacy?dataset_name=...&source_name=manual&version=latest**`: Finalmente, se exportan los datos curados manualmente (`source_name=manual`) en el formato exacto que SpaCy necesita, preparando el terreno para entrenar un modelo más preciso.