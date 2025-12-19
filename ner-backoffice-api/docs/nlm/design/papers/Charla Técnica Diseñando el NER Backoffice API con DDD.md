# Charla Técnica: Diseñando el NER Backoffice API con DDD

## 1. Introducción al Diseño y Recapitulación

¡Bienvenidos a este segundo episodio de nuestra serie sobre el NER Backoffice API! Para quienes se unen por primera vez, nuestro sistema es un "Bibliotecario" de anotaciones de Named Entity Recognition. Su diseño se basa en una filosofía `file-native`, donde el sistema de archivos es la única fuente de verdad, y es `Git-friendly`, lo que facilita el control de versiones y la portabilidad. En la sesión anterior, establecimos los requerimientos funcionales y no funcionales. Hoy, nos sumergiremos en las decisiones de arquitectura y diseño que dan vida a este sistema, todo desde la perspectiva de Domain-Driven Design (DDD). Elegimos DDD deliberadamente porque, para un sistema `file-native` donde las reglas de negocio como las máquinas de estado y la integridad de los datos son primordiales, DDD nos proporciona las herramientas para modelar esta complejidad directamente y evitar que el sistema se degrade en un simple script genérico para mover archivos.

Nuestra hoja de ruta para esta charla se centrará en los pilares que sostienen la arquitectura:

- La estrategia de **Bounded Contexts** como pilar del diseño.
- Un análisis detallado del **Core Domain**, donde reside el valor del negocio.
- El rol de los subdominios de **Soporte y Genéricos**.
- Cómo los conceptos de DDD como **Agregados y Entidades** materializan las reglas de negocio.
- Un ejemplo práctico de un **flujo de trabajo (Use Case)** a través de los contextos.

Para empezar, vamos a desglosar la decisión arquitectónica más importante que tomamos: cómo dividimos el problema usando Bounded Contexts.

## 2. La Estrategia Arquitectónica: Bounded Contexts

En Domain-Driven Design, un **Bounded Context** (Contexto Delimitado) es una frontera explícita dentro de la cual un modelo de dominio particular es consistente y aplicable. Para el NER Backoffice API, esta estrategia es fundamental. Nos permite aislar la complejidad, proteger la lógica de negocio más valiosa y asegurar que cada parte del sistema pueda evolucionar de manera controlada y sin afectar a las demás. Es el mapa que nos guía para no perdernos en la complejidad.

Hemos clasificado nuestros contextos en tres categorías estratégicas, basadas en su valor de negocio y su complejidad técnica.

|   |   |   |
|---|---|---|
|Tipo de Dominio|Bounded Contexts|Justificación Estratégica|
|**Core Domain**|`Project Management`<br>`Annotation`<br>`Entity Management`|**Alto Valor de Negocio + Alta Complejidad.** Contienen la lógica que diferencia nuestro producto y donde reside la mayor parte de las reglas de negocio complejas.|
|**Supporting Subdomain**|`Versioning`<br>`Export`<br>`Import`|**Alto Valor de Negocio + Baja Complejidad.** Habilitan funcionalidades cruciales para el flujo de trabajo, como la colaboración y la integración, pero su lógica es menos compleja que la del núcleo.|
|**Generic Subdomain**|`Storage`<br>`HTTP`|**Bajo Valor de Negocio + Baja Complejidad.** Son capacidades técnicas fundamentales pero no específicas de nuestro dominio. Son problemas resueltos que podemos delegar o incluso reemplazar.|

La lógica detrás de esta separación es clara. El **Core Domain**, como el contexto de `Project Management`, define las reglas únicas sobre cómo se estructura un proyecto y su ciclo de vida; esto es lo que nos hace competitivos. Un subdominio de **Soporte**, como `Versioning`, es vital porque permite la trazabilidad y la colaboración, pero la mecánica de crear versiones y gestionar symlinks no es el negocio en sí mismo. Finalmente, un subdominio **Genérico** como `Storage` es una pieza de infraestructura. Hoy usamos el sistema de archivos, pero gracias a la Arquitectura Hexagonal, mañana podríamos cambiar el _adaptador_ de persistencia por uno que utilice S3 sin que el Core Domain se vea afectado, ya que este solo se comunica a través de _puertos_ definidos.

Ahora que tenemos el mapa general, hagamos zoom en el corazón del sistema: el Core Domain.

## 3. El Corazón del Sistema: Una Inmersión en el Core Domain

El Core Domain es donde se materializa el verdadero valor de negocio del NER Backoffice API. Los contextos de `Project Management`, `Annotation` y `Entity Management` no son solo componentes técnicos; son la encarnación digital de las reglas, procesos y conceptos más críticos de nuestro dominio. Aquí es donde el sistema deja de ser un simple gestor de archivos y se convierte en una herramienta especializada.

### `Project Management Context`

- **Agregado Principal:** `Project`
- **Responsabilidad:** Este agregado es el guardián de la configuración global de un proyecto. Gestiona el conjunto de clases de entidades (`EntityClass`) y gobierna las transiciones de estado del proyecto, asegurando la integridad del ciclo de vida completo.
- **Conexión con los Requerimientos:** Este diseño responde directamente al **User Story 1**. El agregado `Project` implementa las reglas de negocio que validan la unicidad de los códigos de `EntityClass` (criterio 1.2). Además, su máquina de estados interna (`draft`, `active`, `archived`) controla qué operaciones son permitidas en cada fase, satisfaciendo los criterios de aceptación 1.3, 1.4 y 1.5, que restringen las modificaciones en proyectos archivados y, crucialmente, limitan las operaciones a solo _agregar_ nuevas clases de entidades en proyectos activos.

### `Annotation Context`

- **Agregado Principal:** `AnnotationVersion`
- **Responsabilidad:** Es el centro del flujo de trabajo de anotación. Gestiona el ciclo de vida de un conjunto de anotaciones, desde un estado `draft` (borrador) mutable hasta una versión `finalized` (finalizada) inmutable. También valida la consistencia de las entidades anotadas.
- **Conexión con los Requerimientos:** El diseño de este agregado es crucial para el **User Story 3**. Cuando un usuario finaliza un borrador, el agregado `AnnotationVersion` garantiza que se cree una nueva versión inmutable y que el archivo temporal del borrador se elimine (criterio 3.4). Asimismo, antes de aceptar cualquier entidad, valida que sus _offsets_ (posiciones de caracteres) estén dentro de los límites del texto de la oración, cumpliendo con el criterio 3.2.

### `Entity Management Context`

- **Agregado Principal:** `EntityClass`
- **Responsabilidad:** Este agregado es la autoridad maestra sobre el "vocabulario controlado" del proyecto. No se limita a validar; gestiona el ciclo de vida completo (unicidad de códigos, transiciones de estado, reglas de modificación) de las definiciones de entidad. Es el guardián del esquema, una función de negocio crítica que precede a cualquier acto de anotación.
- **Conexión con los Requerimientos:** Este contexto es fundamental para la integridad de los datos. Proporciona la base para cumplir con reglas de negocio críticas como la descrita en el **criterio de aceptación 3.5** y formalizada en nuestra **Propiedad de Correctitud 12**: al consultar anotaciones, el sistema debe validar no solo que las etiquetas de las entidades existan en el esquema del proyecto, sino también que dichas clases de entidad se encuentren en un estado activo.

Con un Core Domain tan bien definido, el siguiente paso es rodearlo de subdominios de soporte que manejen tareas cruciales pero secundarias.

## 4. El Ecosistema de Soporte: Subdominios de Apoyo y Genéricos

El propósito de los subdominios de soporte y genéricos es claro: descargar de responsabilidades al Core Domain. Al aislar funcionalidades auxiliares, permitimos que el núcleo del sistema se mantenga enfocado, limpio y más fácil de mantener. Esta separación también nos da la flexibilidad de evolucionar o incluso reemplazar por completo estas capacidades sin poner en riesgo la lógica de negocio principal.

### Subdominios de Soporte: Habilitadores del Flujo de Trabajo

Estos subdominios, aunque no son el "core", son indispensables para que el sistema sea útil en un entorno de producción real.

- `**Versioning**`: Gestiona la inmutabilidad, el historial de anotaciones y los punteros simbólicos (`symlinks`) como `latest`. Su valor estratégico es manejar la complejidad del historial y la inmutabilidad, liberando al Core Domain de estas preocupaciones. Permite la trazabilidad y la colaboración, fundamentales para los flujos de trabajo de ML, sin contaminar la lógica de negocio central.
- `**Export**`: Se encarga de transformar los datos internos al formato de entrenamiento de SpaCy. Su valor es desacoplar el Core Domain de los formatos específicos y volátiles de las herramientas de ML externas. El Core no necesita saber qué es 'SpaCy'; esa es responsabilidad de este adaptador de soporte, protegiendo al núcleo de dependencias externas.
- `**Import**`: Procesa y valida los resultados de modelos de ML en formato JSONL para incorporarlos al sistema. De manera simétrica al `Export`, este contexto protege al Core actuando como una capa anti-corrupción. Valida y traduce los datos de modelos externos a un formato que el dominio entiende, evitando que la lógica de negocio se contamine con detalles de implementación de herramientas de terceros.

### Subdominios Genéricos: La Infraestructura Intercambiable

Estos contextos abordan problemas técnicos que no son específicos del dominio de anotación NER. Son problemas ya resueltos por la industria.

Los contextos de `Storage` y `HTTP` se consideran genéricos porque manejan tareas de infraestructura: leer y escribir archivos o gestionar peticiones web. Nuestra arquitectura hexagonal define "puertos" (interfaces) que el Core Domain utiliza, y estos contextos actúan como "adaptadores" que implementan esas interfaces. Esto significa que podríamos reemplazar el adaptador de `Storage` basado en el sistema de archivos por uno que use S3 o cualquier otro proveedor de almacenamiento en la nube sin cambiar una sola línea de código en la lógica de negocio.

Ahora que hemos visto todas las piezas del rompecabezas, veamos cómo interactúan para cumplir con un caso de uso clave: la importación y finalización de una anotación.

## 5. Poniendo Todo en Marcha: Anatomía de un Caso de Uso

Para ilustrar cómo colaboran estos contextos, analicemos un flujo de trabajo completo y de alto valor: **"Importar anotaciones de un modelo de ML y finalizarlas para crear una nueva versión oficial"**. Este proceso, que abarca los User Stories 4 y 5, demuestra la perfecta orquestación entre múltiples Bounded Contexts. En este flujo, el `Import Context` actúa como un **Servicio de Aplicación**, orquestando la colaboración entre los otros contextos (`Annotation`, `Storage`, `Versioning`) para cumplir el caso de uso, sin contener lógica de dominio propia. Esta separación es clave para mantener un Core Domain limpio.

El flujo se desarrolla en la siguiente secuencia de pasos:

1. `**HTTP Context**`: Todo comienza aquí. El sistema recibe una petición `POST /import` que contiene un archivo JSONL con las anotaciones generadas por un modelo. Este contexto valida el formato de la solicitud (headers, tipo de contenido, etc.) antes de pasarla a la siguiente capa.
2. `**Import Context**`: Este subdominio de soporte actúa como el director de orquesta para la importación. Primero, valida el contenido del archivo JSONL línea por línea para asegurar que cumple con el esquema esperado (criterio 4.3). A continuación, extrae los metadatos del modelo (nombre, versión, parámetros) del encabezado del archivo para documentar el origen de los datos (criterio 4.2).
3. `**Annotation Context**`: Una vez validados los datos, el `Import Context` le pide al `Annotation Context` que cree una nueva `AnnotationVersion`. Esta versión nace en estado `draft`, lo que significa que es un borrador temporal que puede ser revisado antes de oficializarse.
4. `**Storage Context**`: El `Annotation Context` delega la escritura física del archivo JSONL del borrador al `Storage Context`, que se encarga de realizar la operación de manera atómica para garantizar la consistencia en el sistema de archivos.
5. **Finalización (Acción del Usuario)**: En un segundo paso, el usuario decide que el borrador importado es correcto y envía una petición para finalizarlo.
6. `**Annotation Context**`: Recibe la solicitud de finalización y gestiona la transición de estado de la `AnnotationVersion` de `draft` a `finalized`. Como parte de esta transición, se asegura de eliminar el archivo temporal del borrador, cumpliendo con la regla de negocio de que los borradores no persisten una vez finalizados (criterio 3.4).
7. `**Versioning Context**`: Inmediatamente después, el `Annotation Context` invoca al `Versioning Context`. Este contexto es el responsable de crear la versión inmutable, asignándole un _timestamp_ único (criterio 5.1). Además, actualiza el `symlink` `latest` para que apunte a esta nueva versión recién creada, haciéndola accesible de forma inmediata como la más reciente (criterio 5.2).

Este flujo ilustra perfectamente cómo la separación de responsabilidades entre contextos crea un sistema robusto y fácil de entender. Cada contexto tiene un trabajo específico y bien definido, lo que reduce la complejidad y aumenta la mantenibilidad.

## 6. Conclusión y Próximos Pasos

Para concluir, hemos visto cómo el diseño del NER Backoffice API se fundamenta en pilares sólidos. La combinación de una filosofía `file-native`, una Arquitectura Hexagonal y, sobre todo, una estricta aplicación de los principios de Domain-Driven Design, nos ha permitido construir un sistema que es, por diseño, portable, versionable y altamente mantenible. La estrategia de Bounded Contexts nos dio el mapa, y los Agregados como `Project` y `AnnotationVersion` se convirtieron en los guardianes inteligentes de nuestras reglas de negocio más valiosas.

Gracias por acompañarnos en esta inmersión técnica. El diseño de software es un viaje continuo, y todavía hay mucho por explorar. En una próxima charla, podríamos explorar nuestra estrategia dual de testing. Esta rigurosa separación de responsabilidades que hemos discutido es lo que nos permite definir y verificar formalmente nuestro sistema contra 38 propiedades de correctitud distintas usando _property-based testing_. Nuestra arquitectura no es solo limpia; es demostrablemente correcta. Alternativamente, podríamos discutir cómo planeamos evolucionar la arquitectura para añadir futuros contextos, como uno de sugerencias de ML o de métricas de evaluación, para seguir expandiendo el valor de negocio del sistema. ¡Hasta la próxima!