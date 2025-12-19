# Mapeo de Casos de Uso a Contextos Delimitados (Bounded Contexts) en la API NER Backoffice

### 1. Introducción: Conectando las Necesidades del Usuario con el Diseño Arquitectónico

Este informe deconstruye la arquitectura de la API NER Backoffice para revelar cómo una decisión estratégica, a primera vista radical, responde directamente a las necesidades del usuario. La elección de una filosofía "File-Native" —utilizando el sistema de archivos como única fuente de verdad sin una base de datos tradicional— es un acto deliberado que prioriza la portabilidad radical y la integración nativa con herramientas como Git. Este enfoque, sin embargo, introduce un compromiso explícito: sacrifica el rendimiento en escenarios de alta concurrencia. El propósito de este análisis es demostrar cómo los principios de Domain-Driven Design (DDD) no solo hacen viable esta decisión, sino que la convierten en una ventaja estratégica. A continuación, analizaremos los flujos de trabajo clave, mapeando cada caso de uso a los "Bounded Contexts" responsables de su ejecución para revelar la robustez y escalabilidad del diseño.

### 2. Visión General de la Arquitectura: Los Contextos Delimitados (Bounded Contexts)

La decisión estratégica de anclar la arquitectura en Bounded Contexts es el pilar que evita el colapso hacia una "gran bola de lodo", un riesgo omnipresente en sistemas complejos. Estos contextos actúan como "muros de contención conceptuales", dividiendo el dominio en subproblemas cohesivos con fronteras explícitas y responsabilidades únicas. Esto garantiza que la lógica de negocio permanezca aislada y predecible.

La arquitectura se estratifica en tres niveles, permitiendo enfocar el esfuerzo de ingeniería donde genera mayor valor. El Dominio Central contiene las "joyas de la corona", la lógica que define la ventaja competitiva del producto. Los Subdominios de Soporte son necesarios pero menos complejos, y los Subdominios Genéricos representan la "plomería intercambiable" que sostiene al sistema.

|   |   |   |
|---|---|---|
|Nivel|Bounded Context|Responsabilidad Principal|
|**Dominio Central**|`Project Management`|Gestiona el ciclo de vida, los estados y las reglas de negocio de los proyectos de anotación.|
||`Annotation`|Maneja el flujo de trabajo de anotación, desde el borrador editable hasta la versión finalizada e inmutable.|
||`Entity Management`|Define y valida el esquema de las entidades (clases, etiquetas, estados) que se usan en las anotaciones.|
|**Subdominio de Soporte**|`Versioning`|Maneja la creación de versiones inmutables, la generación de manifiestos y la gestión de punteros (`symlinks`).|
||`Export`|Traduce los datos del dominio interno a formatos de sistemas externos, como SpaCy, para entrenamiento de modelos.|
||`Import`|Ingiera y valida datos de fuentes externas (p. ej., resultados de modelos de ML) al modelo de dominio.|
|**Subdominio Genérico**|`Storage`|Abstrae las operaciones de bajo nivel de lectura/escritura en el sistema de archivos (JSON, JSONL).|
||`HTTP`|Gestiona las peticiones y respuestas de la API web, incluyendo la validación de entradas y el manejo de errores.|

Dentro de cada contexto, son los **Agregados** (ej. `Project`, `AnnotationVersion`) los que actúan como guardianes de las reglas de negocio, garantizando que cualquier operación mantenga al sistema en un estado consistente. Con este mapa arquitectónico establecido, procederemos a analizar cómo estos contextos colaboran para materializar los flujos de usuario específicos.

### 3. Análisis de Flujos por Caso de Uso

En esta sección, se desglosarán los requerimientos clave del sistema, mostrando paso a paso cómo los diferentes Bounded Contexts colaboran para cumplir con las historias de usuario. Este análisis detallado evidencia la coherencia entre los requisitos funcionales y la implementación técnica, demostrando la solidez del diseño.

#### 3.1. Caso de Uso 1: Creación y Gestión de un Proyecto de Anotación (Req. 1)

- **Historia de Usuario:** _"Como desarrollador de ML, quiero crear proyectos de anotación NER con clases de entidades personalizadas, para poder organizar y categorizar el trabajo de anotación según mis necesidades específicas."_
- **Contextos Involucrados:**
    - `Project Management (Core)`
    - `Entity Management (Core)`
    - `Storage (Generic)`
    - `HTTP (Generic)`
- **Explicación del Flujo:**
    1. La solicitud de creación del proyecto es recibida y validada inicialmente por el `HTTP Context`.
    2. La lógica principal es orquestada por el `Project Management Context`. Su agregado `Project` es el responsable de validar las reglas de negocio críticas, como la unicidad de los códigos de `EntityClass` (**Req. 1.2**) y las transiciones de estado permitidas, por ejemplo, impidiendo modificaciones en un proyecto archivado (**Req. 1.5**).
    3. Este contexto invoca al `Entity Management Context` para delegar la validación específica del esquema de entidades.
    4. Una vez validada la lógica de negocio, el `Storage Context` es instruido para ejecutar las operaciones de bajo nivel: crear la estructura de directorios y escribir el archivo `project.json` en el disco (**Req. 1.1**).
    5. Esta colaboración garantiza la propiedad de correctitud **Property 1: Project creation generates valid file structure**, asegurando que cada nuevo proyecto nazca en un estado consistente y estructuralmente válido.

#### 3.2. Caso de Uso 2: Anotación en Modo Borrador y Finalización (Req. 3)

- **Historia de Usuario:** _"Como anotador, quiero crear y gestionar anotaciones manuales en modo draft, para poder trabajar iterativamente antes de finalizar una versión."_
- **Contextos Involucrados:**
    - `Annotation (Core)`
    - `Versioning (Supporting)`
    - `Storage (Generic)`
- **Explicación del Flujo:**
    1. **Guardado del Borrador:** El `Annotation Context` gestiona el agregado `AnnotationVersion` en su estado "borrador", validando reglas de negocio como que los _offsets_ de las entidades estén dentro de los límites del texto (**Req. 3.2**). Luego, instruye al `Storage Context` para que escriba los cambios en el archivo temporal `draft` en formato JSONL (**Req. 3.3**).
    2. **Finalización:** Cuando el usuario decide finalizar, el `Annotation Context` inicia la transición de estado.
    3. Se invoca entonces al `Versioning Context`, especialista en crear versiones inmutables. Su responsabilidad es generar los metadatos de la versión y actualizar el enlace simbólico (`symlink`) "latest" para que apunte a esta nueva versión (**Req. 3.4** y **5.2**).
    4. Nuevamente, es el `Storage Context` el que ejecuta las operaciones físicas: crear el nuevo archivo de versión y eliminar el archivo `draft` temporal.
    5. Este flujo materializa de forma directa la **Property 11: Finalization creates immutable version** y la **Property 19: Latest pointer maintenance**, satisfaciendo las necesidades críticas de auditabilidad e inmutabilidad.

#### 3.3. Caso de Uso 3: Importación de Resultados de ML (Req. 4)

- **Historia de Usuario:** _"Como investigador de ML, quiero importar resultados de modelos de ML como fuentes de anotación separadas, para poder comparar y evaluar diferentes enfoques de NER."_
- **Contextos Involucrados:**
    - `Import (Supporting)`
    - `Versioning (Supporting)`
    - `Storage (Generic)`
- **Explicación del Flujo:**
    1. El `Import Context` actúa como una **Capa Anticorrupción**. Funciona como un "cuerpo diplomático de intérpretes" en la frontera del sistema: intercepta los datos externos, valida su formato (JSONL) y los traduce cuidadosamente al modelo canónico del dominio antes de permitir su ingreso (**Req. 4.3**).
    2. Una vez validados, el contexto orquesta la creación de una nueva fuente de anotación, preservando metadatos del modelo en el encabezado del archivo (**Req. 4.1** y **4.2**).
    3. A continuación, utiliza los servicios del `Versioning Context` para crear una nueva versión finalizada directamente, sin pasar por un estado de borrador.
    4. Finalmente, el `Storage Context` es el responsable de escribir los archivos físicos en la estructura de directorios del proyecto, materializando la importación.

#### 3.4. Caso de Uso 4: Exportación de Datos para Entrenamiento (Req. 6)

- **Historia de Usuario:** _"Como usuario del sistema, quiero exportar anotaciones a formato SpaCy, para poder entrenar modelos de ML con los datos anotados."_
- **Contextos Involucrados:**
    - `Export (Supporting)`
    - `Annotation (Core)`
    - `Storage (Generic)`
- **Explicación del Flujo:**
    1. El `Export Context` recibe la solicitud para generar un archivo en el formato específico de SpaCy (**Req. 6.1**).
    2. Para obtener los datos, consulta al `Annotation Context` solicitando una versión específica de las anotaciones (**Req. 6.3**). A su vez, el `Storage Context` lee el archivo de versión correspondiente del disco.
    3. La responsabilidad principal del `Export Context` es la transformación. Convierte los datos del modelo de dominio interno al formato JSON que SpaCy requiere, preservando los índices de línea originales si se trata de una exportación dispersa (_sparse_) (**Req. 6.2**).
    4. Al igual que `Import`, este contexto es otra **Capa Anticorrupción** que protege al dominio central del "desorden de sistemas ajenos", aislando la lógica de negocio de las complejidades de formatos externos.

Este análisis detallado demuestra cómo la arquitectura distribuye las responsabilidades de forma lógica. La siguiente matriz resume estas interacciones a un nivel más alto.

### 4. Matriz de Mapeo: Requerimientos vs. Bounded Contexts

Esta matriz ofrece un resumen visual de alto nivel de las interacciones analizadas previamente. Permite identificar rápidamente qué componentes arquitectónicos son responsables de cada funcionalidad clave del sistema, destacando la separación de responsabilidades y los puntos de colaboración.

|   |   |   |   |   |   |   |   |   |
|---|---|---|---|---|---|---|---|---|
|Requerimiento / Caso de Uso|`Project Mgmt`|`Annotation`|`Entity Mgmt`|`Versioning`|`Export`|`Import`|`Storage`|`HTTP`|
|**Req 1:** Gestión de Proyectos|X||X||||X|X|
|**Req 2:** Gestión de Datasets (Append-only)||X|||||X|X|
|**Req 3:** Anotación (Draft y Finalización)||X||X|||X|X|
|**Req 4:** Importación de Resultados ML||||X||X|X|X|
|**Req 5:** Versionado Automático||||X|||X|X|
|**Req 6:** Exportación a Formato SpaCy||X|||X||X|X|
|**Req 7:** Portabilidad y Git-Friendly|||||||X||
|**Req 8:** Parsing y Serialización|||||||X|X|
|**Req 9:** Consistencia de la API REST|||||||X|X|

Esta visión consolidada nos permite extraer conclusiones estratégicas sobre la efectividad del diseño.

### 5. Conclusiones Estratégicas del Diseño

La tecnología está completamente al servicio del dominio del negocio, no al revés. Este análisis demuestra que la separación de responsabilidades a través de Bounded Contexts no es un ejercicio académico, sino una decisión estratégica con implicaciones prácticas directas. La arquitectura resultante no solo cumple con los requerimientos actuales, sino que está diseñada para evolucionar de manera controlada y sostenible.

Las ventajas clave de esta arquitectura son:

- **Evolución Controlada:** La estrategia de evolución (Core vs. Supporting vs. Generic) define un camino claro para el crecimiento. Añadir un nuevo contexto para sugerencias de ML encajaría como un "Subdominio de Soporte", sin requerir "cirugía a corazón abierto" en la lógica central.
- **Robustez y Confiabilidad:** El mapeo de requerimientos a "Correctness Properties" permite un cambio fundamental en la filosofía de pruebas. Utilizando herramientas como `hypothesis`, se pasa de probar que "el código funciona" a demostrar de manera programática que "la promesa hecha al usuario es irrompible", generando una confianza excepcional en el sistema.
- **Mantenibilidad:** Al aislar la lógica de negocio pura (Dominio Central) de la infraestructura (Subdominios Genéricos), el sistema gana una flexibilidad inmensa. Se podría reemplazar por completo el `Storage Context` para usar un formato binario en lugar de JSONL, y mientras se respete la interfaz, el núcleo del sistema no se vería afectado.
- **Claridad Conceptual:** La claridad del modelo de dominio, sus agregados y sus reglas es lo que permite la flexibilidad técnica. Los componentes como FastAPI o los enlaces simbólicos son meras herramientas; el verdadero protagonista es el dominio del problema.

Como reflexión final, este diseño "File-Native", optimizado para la portabilidad bajo la metáfora del "Bibliotecario", presenta un interesante desafío a futuro. Dado el plan de añadir anotación colaborativa: **¿cuál sería el mayor desafío que la concurrencia de múltiples usuarios plantearía a este sistema y cómo tendría que evolucionar la filosofía del "Bibliotecario" para convertirse, quizás, en un "controlador de tráfico aéreo" de anotaciones?** Esta pregunta guiará las próximas decisiones arquitectónicas críticas.