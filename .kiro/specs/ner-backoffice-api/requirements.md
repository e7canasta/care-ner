# Requirements Document

## Introduction

El NER Backoffice API es un sistema de almacenamiento y gestión de anotaciones para Named Entity Recognition (NER) que sigue una filosofía file-native sin base de datos. El sistema actúa como un "bibliotecario" que almacena, versiona y recupera anotaciones de múltiples fuentes (manual, ML, consenso) utilizando el sistema de archivos como fuente de verdad única. Está diseñado para ser git-friendly, portable y auto-contenido.

## Glossary

- **NER_API**: El sistema de API backend para gestión de anotaciones NER
- **Project**: Agregado raíz que contiene metadatos, clases de entidades y referencias a datasets
- **Dataset**: Colección de oraciones (corpus) almacenadas como texto plano
- **Annotation**: Registro individual que contiene texto y entidades identificadas
- **AnnotationVersion**: Colección versionada de anotaciones de una fuente específica
- **EntityClass**: Definición de tipo de entidad (código, etiqueta, color)
- **Source**: Origen de las anotaciones (manual, spacy-base, consensus, etc.)
- **JSONL**: Formato JSON Lines donde cada línea es un objeto JSON válido
- **Manifest**: Registro de metadatos que indexa versiones y fuentes disponibles
- **Python Client**: Cliente Python (`care.ner.client`) que consume la API con patrón Active Record
- **Chunk**: Segmento paginado de oraciones para iteración lazy del cliente
- **Upload**: Operación de carga masiva de oraciones desde archivo o lista

## Requirements

### Requirement 1

**User Story:** Como desarrollador de ML, quiero crear proyectos de anotación NER con clases de entidades personalizadas, para poder organizar y categorizar el trabajo de anotación según mis necesidades específicas.

#### Acceptance Criteria

1. WHEN un usuario crea un proyecto THEN el NER_API SHALL generar un directorio de proyecto con estructura file-native
2. WHEN se especifican clases de entidades THEN el NER_API SHALL validar que cada clase tenga código único y etiqueta válida
3. WHEN un proyecto está en estado draft THEN el NER_API SHALL permitir agregar, editar y eliminar clases de entidades
4. WHEN un proyecto transiciona a estado active THEN el NER_API SHALL permitir solo agregar nuevas clases de entidades
5. WHEN un proyecto está en estado archived THEN el NER_API SHALL prevenir cualquier modificación a las clases de entidades

### Requirement 2

**User Story:** Como anotador, quiero gestionar datasets de oraciones de forma append-only, para mantener la estabilidad de los índices de línea que referencian las anotaciones.

#### Acceptance Criteria

1. WHEN se crea un dataset THEN el NER_API SHALL almacenar las oraciones en formato texto plano UTF-8 con una oración por línea
2. WHEN se agregan oraciones a un dataset THEN el NER_API SHALL anexar al final del archivo sin modificar líneas existentes
3. WHEN un dataset está en estado mutable THEN el NER_API SHALL permitir agregar nuevas oraciones
4. WHEN un dataset transiciona a estado frozen THEN el NER_API SHALL prevenir cualquier modificación al contenido
5. WHEN se consulta una oración por índice THEN el NER_API SHALL retornar la oración correspondiente usando numeración 1-indexada

### Requirement 3

**User Story:** Como anotador, quiero crear y gestionar anotaciones manuales en modo draft, para poder trabajar iterativamente antes de finalizar una versión.

#### Acceptance Criteria

1. WHEN se crea una anotación draft THEN el NER_API SHALL almacenar en formato JSONL con header de metadatos auto-contenido
2. WHEN se agrega una entidad a una anotación THEN el NER_API SHALL validar que los offsets de caracteres sean válidos para el texto de la oración
3. WHEN se guarda una anotación draft THEN el NER_API SHALL anexar o actualizar el registro en el archivo JSONL correspondiente
4. WHEN se finaliza un draft THEN el NER_API SHALL crear una versión inmutable y eliminar el archivo draft temporal
5. WHEN se consultan anotaciones por línea THEN el NER_API SHALL retornar las entidades con sus offsets y etiquetas validadas contra las clases del proyecto

### Requirement 4

**User Story:** Como investigador de ML, quiero importar resultados de modelos de ML como fuentes de anotación separadas, para poder comparar y evaluar diferentes enfoques de NER.

#### Acceptance Criteria

1. WHEN se importan anotaciones de ML THEN el NER_API SHALL crear una nueva fuente con metadatos del modelo
2. WHEN se especifican parámetros del modelo THEN el NER_API SHALL almacenar la configuración en el header de metadatos
3. WHEN se importa un archivo JSONL THEN el NER_API SHALL validar el formato y crear la versión correspondiente
4. WHEN se consultan fuentes disponibles THEN el NER_API SHALL listar todas las fuentes con sus versiones y metadatos
5. WHEN se accede a una versión específica THEN el NER_API SHALL resolver symlinks y retornar el contenido correcto

### Requirement 5

**User Story:** Como administrador de datos, quiero que el sistema mantenga versionado automático de anotaciones, para preservar el historial y permitir comparaciones entre versiones.

#### Acceptance Criteria

1. WHEN se finaliza un draft THEN el NER_API SHALL crear una versión inmutable con timestamp y metadatos completos
2. WHEN se crea una nueva versión THEN el NER_API SHALL actualizar el symlink "latest" para apuntar a la versión más reciente
3. WHEN se consulta el manifest THEN el NER_API SHALL regenerar los metadatos desde los headers JSONL como fuente de verdad
4. WHEN se accede a "latest" THEN el NER_API SHALL resolver el symlink y retornar la versión más reciente
5. WHEN se listan versiones THEN el NER_API SHALL mostrar todas las versiones disponibles con sus metadatos y estados

### Requirement 6

**User Story:** Como usuario del sistema, quiero exportar anotaciones a formato SpaCy, para poder entrenar modelos de ML con los datos anotados.

#### Acceptance Criteria

1. WHEN se solicita exportación SpaCy THEN el NER_API SHALL generar formato JSON compatible con spaCy training
2. WHEN se exportan anotaciones sparse THEN el NER_API SHALL incluir solo las oraciones anotadas preservando los índices de línea originales
3. WHEN se especifica una versión de anotación THEN el NER_API SHALL exportar únicamente esa versión específica
4. WHEN se incluyen metadatos en la exportación THEN el NER_API SHALL agregar información de clases de entidades y configuración del proyecto
5. WHEN se serializa la exportación THEN el NER_API SHALL implementar un pretty printer para permitir round-trip testing del formato

### Requirement 7

**User Story:** Como desarrollador, quiero que el sistema sea completamente portable y git-friendly, para poder versionar proyectos completos y compartirlos fácilmente.

#### Acceptance Criteria

1. WHEN se crea cualquier archivo THEN el NER_API SHALL usar rutas relativas sin dependencias externas
2. WHEN se respalda un proyecto THEN el NER_API SHALL permitir copiar el directorio completo como backup funcional
3. WHEN se restaura desde backup THEN el NER_API SHALL funcionar inmediatamente sin configuración adicional
4. WHEN se almacenan metadatos THEN el NER_API SHALL usar headers JSONL auto-contenidos como fuente de verdad única
5. WHEN se regeneran índices THEN el NER_API SHALL reconstruir manifest.json desde los headers JSONL existentes

### Requirement 8

**User Story:** Como desarrollador, quiero que el sistema maneje correctamente el parsing y serialización de datos, para garantizar la integridad y consistencia de la información almacenada.

#### Acceptance Criteria

1. WHEN se parsea un archivo JSONL THEN el NER_API SHALL validar cada línea contra el esquema definido
2. WHEN se serializa datos a JSONL THEN el NER_API SHALL implementar un pretty printer para formato legible
3. WHEN se realiza round-trip de serialización THEN el NER_API SHALL preservar la estructura y contenido original de los datos
4. WHEN se parsean metadatos de headers THEN el NER_API SHALL validar la estructura del objeto _meta
5. WHEN se detectan errores de parsing THEN el NER_API SHALL reportar la línea específica y tipo de error encontrado

### Requirement 9

**User Story:** Como usuario de la API, quiero endpoints REST claros y consistentes, para poder integrar el sistema con herramientas externas y frontends.

#### Acceptance Criteria

1. WHEN se accede a un endpoint THEN el NER_API SHALL retornar respuestas JSON estructuradas con códigos HTTP apropiados
2. WHEN ocurre un error de validación o procesamiento THEN el NER_API SHALL retornar mensajes de error descriptivos con códigos de estado HTTP correctos
3. WHEN se validan parámetros de entrada THEN el NER_API SHALL rechazar requests con datos inválidos antes del procesamiento
4. WHEN se manejan requests concurrentes THEN el NER_API SHALL mantener consistencia de datos usando operaciones atómicas de escritura
5. WHEN se consultan colecciones grandes THEN el NER_API SHALL soportar paginación con offset y limit para datasets y anotaciones

### Requirement 10

**User Story:** Como usuario del cliente Python, quiero iterar sobre oraciones de un dataset de forma lazy y paginada, para poder procesar corpus grandes sin cargar todo en memoria.

#### Acceptance Criteria

1. WHEN el cliente solicita un chunk de oraciones THEN el NER_API SHALL retornar una lista con formato [{"index": int, "text": str}, ...]
2. WHEN se especifican parámetros offset y limit THEN el NER_API SHALL retornar el segmento correspondiente del dataset
3. WHEN el offset excede el número de oraciones THEN el NER_API SHALL retornar una lista vacía sin error

### Requirement 11

**User Story:** Como usuario del cliente Python, quiero cargar oraciones desde archivos de texto o JSON, para poder poblar datasets de forma eficiente sin escribir código de parsing.

#### Acceptance Criteria

1. WHEN se envía contenido con Content-Type text/plain THEN el NER_API SHALL parsear una oración por línea (UTF-8)
2. WHEN se envía contenido con Content-Type application/json THEN el NER_API SHALL extraer oraciones del campo "sentences" del JSON
3. WHEN la carga es exitosa THEN el NER_API SHALL retornar {"lines_added": int, "lines_count": int}
4. WHEN el contenido tiene encoding inválido THEN el NER_API SHALL retornar error 400 con mensaje descriptivo

### Requirement 12

**User Story:** Como usuario del cliente Python, quiero consultar y guardar anotaciones por índice de oración, para poder trabajar con el patrón Active Record del cliente sin conocer la estructura interna de versiones.

#### Acceptance Criteria

1. WHEN se consulta una anotación con source y sentence_index THEN el NER_API SHALL retornar la anotación del draft correspondiente con sus entidades
2. WHEN no existe anotación para el índice solicitado THEN el NER_API SHALL retornar error 404 con mensaje descriptivo
3. WHEN se guarda una anotación con formato {"source", "sentence_index", "entities"} THEN el NER_API SHALL crear o actualizar el registro en el draft correspondiente
4. WHEN las entidades tienen formato [{"start", "end", "label"}] THEN el NER_API SHALL validar que los offsets sean válidos contra el texto de la oración

### Requirement 13

**User Story:** Como integrador de sistemas, quiero que la API responda en rutas con y sin prefijo de versión, para poder usar el servidor con clientes legacy sin modificar sus configuraciones.

#### Acceptance Criteria

1. WHEN se accede a un endpoint con prefijo /api/v1/ THEN el NER_API SHALL procesar la solicitud y retornar la respuesta correspondiente
2. WHEN se accede al mismo endpoint sin prefijo THEN el NER_API SHALL procesar la solicitud de forma idéntica al endpoint versionado
3. WHEN se documentan los endpoints THEN el NER_API SHALL indicar ambas rutas disponibles en la documentación OpenAPI