# Guía de Estudio: NER Backoffice API

Esta guía está diseñada para evaluar y reforzar la comprensión de los requisitos y la arquitectura del sistema NER Backoffice API, un sistema de gestión de anotaciones para Reconocimiento de Entidades Nombradas (NER).

## Cuestionario de Repaso

Responda las siguientes preguntas en 2-3 oraciones, basándose exclusivamente en el contexto proporcionado.

1. ¿Cuál es la filosofía de diseño fundamental del NER Backoffice API y qué rol desempeña en la gestión de anotaciones?
2. ¿Qué restricciones se aplican a la gestión de Clases de Entidades cuando un proyecto pasa del estado `draft` al estado `active` y `archived`?
3. ¿Por qué es crucial que los datasets sean gestionados en modo `append-only` y qué estado de un dataset previene cualquier modificación?
4. Describa el proceso que ocurre cuando un `draft` de anotaciones manuales es finalizado. ¿Qué artefactos se crean y cuáles se eliminan?
5. ¿Cómo asegura el sistema la integridad del historial de anotaciones y qué función cumple el symlink `latest`?
6. ¿Cuál es la "fuente de verdad única" del sistema para los metadatos y cómo se utiliza para reconstruir el `manifest`?
7. Explique cómo el sistema maneja las anotaciones `sparse` (dispersas) durante el proceso de exportación al formato SpaCy.
8. ¿Qué es el formato JSONL y cómo lo utiliza el sistema para almacenar tanto las anotaciones como los metadatos?
9. Describa dos criterios de aceptación clave que garantizan la portabilidad y compatibilidad con Git del sistema.
10. ¿Cómo gestiona la API los errores de validación de datos de entrada y las solicitudes concurrentes para mantener la consistencia?

--------------------------------------------------------------------------------

## Clave de Respuestas

1. La filosofía de diseño del NER Backoffice API es ser un sistema `file-native` sin base de datos, actuando como un "bibliotecario". Su rol es almacenar, versionar y recuperar anotaciones de múltiples fuentes utilizando el sistema de archivos como fuente de verdad única, lo que lo hace portable y auto-contenido.
2. Cuando un proyecto está en estado `draft`, se pueden agregar, editar y eliminar clases de entidades. Al pasar a `active`, solo se permite agregar nuevas clases. En el estado `archived`, se previene cualquier tipo de modificación a las clases de entidades.
3. Los datasets son `append-only` para mantener la estabilidad de los índices de línea que referencian las anotaciones, asegurando que las referencias no se invaliden. El estado `frozen` es el que previene cualquier modificación al contenido del archivo del dataset.
4. Cuando un `draft` de anotaciones es finalizado, el sistema crea una versión inmutable con timestamp y metadatos completos. Posteriormente, el archivo `draft` temporal que contenía el trabajo en progreso es eliminado.
5. El sistema asegura la integridad del historial mediante un versionado automático que crea una versión inmutable cada vez que se finaliza un trabajo. El symlink `latest` se actualiza automáticamente para apuntar siempre a la versión más reciente, facilitando el acceso a la última iteración.
6. La "fuente de verdad única" son los headers auto-contenidos dentro de los archivos JSONL de cada versión de anotación. El `manifest.json`, que funciona como un índice, se puede regenerar en cualquier momento leyendo estos headers, asegurando la consistencia sin una base de datos central.
7. Durante la exportación a formato SpaCy, si las anotaciones son `sparse`, el sistema incluye únicamente las oraciones que han sido anotadas. Sin embargo, preserva los índices de línea originales para mantener la correspondencia con el dataset completo.
8. JSONL (JSON Lines) es un formato donde cada línea de un archivo es un objeto JSON válido e independiente. El sistema lo utiliza para almacenar las anotaciones y para incrustar metadatos en un header (`_meta`) dentro de los mismos archivos, haciéndolos auto-contenidos.
9. Dos criterios clave son el uso exclusivo de rutas relativas para todos los archivos, eliminando dependencias externas, y el almacenamiento de metadatos en headers JSONL auto-contenidos. Esto permite que un proyecto completo pueda ser respaldado y restaurado simplemente copiando su directorio.
10. La API rechaza solicitudes con datos de entrada inválidos antes de procesarlos y retorna mensajes de error descriptivos con códigos de estado HTTP apropiados. Para manejar la concurrencia, utiliza operaciones de escritura atómicas para mantener la consistencia de los datos.

--------------------------------------------------------------------------------

## Preguntas de Ensayo

Responda las siguientes preguntas en formato de ensayo, sintetizando información de múltiples requisitos para formar una respuesta completa.

1. Analice cómo la arquitectura `file-native` y el uso de headers JSONL como "fuente de verdad única" contribuyen a los objetivos de portabilidad, versionado con Git y auto-contenido del NER Backoffice API.
2. Describa el ciclo de vida completo de un `Project`, desde su creación en estado `draft` hasta su eventual archivo. Explique cómo interactúan las Clases de Entidades, los Datasets y las AnnotationVersions en cada etapa.
3. Compare y contraste el flujo de trabajo para generar una versión de anotación `manual` con el de importar una versión desde un modelo de Machine Learning (ej. `spacy-base`). ¿Qué artefactos y metadatos son únicos para cada `Source`?
4. Explique la importancia de la inmutabilidad en el diseño del sistema, enfocándose en los estados `frozen` para los datasets y la creación de versiones inmutables para las anotaciones. ¿Qué problemas previene este enfoque?
5. Basado en los requisitos de la API REST, discuta cómo un desarrollador de frontend interactuaría con el sistema para construir una interfaz de anotación. ¿Qué endpoints y funcionalidades (como paginación y manejo de errores) serían críticos para una experiencia de usuario fluida?

--------------------------------------------------------------------------------

## Glosario de Términos Clave

|   |   |
|---|---|
|Término|Definición|
|**NER_API**|El sistema de API backend para gestión de anotaciones NER.|
|**Project**|Agregado raíz que contiene metadatos, clases de entidades y referencias a datasets.|
|**Dataset**|Colección de oraciones (corpus) almacenadas como texto plano.|
|**Annotation**|Registro individual que contiene texto y entidades identificadas.|
|**AnnotationVersion**|Colección versionada de anotaciones de una fuente específica.|
|**EntityClass**|Definición de tipo de entidad (código, etiqueta, color).|
|**Source**|Origen de las anotaciones (manual, spacy-base, consensus, etc.).|
|**JSONL**|Formato JSON Lines donde cada línea es un objeto JSON válido.|
|**Manifest**|Registro de metadatos que indexa versiones y fuentes disponibles.|