# El Viaje de una Anotación: Un Recorrido por el Flujo de Trabajo NER

### Introducción: Conociendo a nuestro Bibliotecario de Anotaciones

El sistema `NER Backoffice API` es una plataforma especializada en la gestión y almacenamiento de anotaciones para el Reconocimiento de Entidades Nombradas (NER). Piense en él como un **bibliotecario digital**: un sistema experto que almacena, versiona y recupera anotaciones de diversas fuentes, ya sean manuales, generadas por modelos de Machine Learning, o consolidadas a través de un proceso de consenso.

Su funcionamiento se basa en tres principios de diseño fundamentales que garantizan su robustez y flexibilidad:

- **Filosofía** `**file-native**` **sin base de datos:** Utiliza el sistema de archivos como la única fuente de verdad, eliminando la necesidad de una base de datos externa y compleja.
- **Diseño** `**git-friendly**`**:** Toda la estructura de un proyecto puede ser versionada y compartida fácilmente usando herramientas como Git, promoviendo la colaboración y la reproducibilidad.
- **Arquitectura** `**auto-contenido**`**:** Cada proyecto contiene toda la información necesaria para funcionar de manera independiente, lo que lo hace completamente portable.

Acompáñenos en este recorrido para seguir el ciclo de vida completo de un proyecto de anotación, desde su concepción inicial hasta su uso final en el entrenamiento de un nuevo modelo de inteligencia artificial.

--------------------------------------------------------------------------------

### 1. El Origen: Creación del Proyecto (El Desarrollador de ML)

Todo gran proyecto de Machine Learning comienza con una idea y una estructura sólida. En esta primera etapa, el **Desarrollador de ML** sienta las bases para todo el trabajo futuro.

**User Story:** "Como desarrollador de ML, quiero crear proyectos de anotación NER con clases de entidades personalizadas, para poder organizar y categorizar el trabajo de anotación según mis necesidades específicas."

El primer paso es la creación del proyecto. La API genera automáticamente una estructura de directorios `file-native` que organiza de manera lógica los metadatos, las clases de entidades y los datasets. Un aspecto crucial de esta fase es la gestión de las clases de entidades (ej. "PERSONA", "LUGAR", "ORGANIZACIÓN"), cuyo ciclo de vida está estrictamente controlado por el estado del proyecto.

La siguiente tabla resume cómo el estado del proyecto dicta las acciones permitidas, garantizando un equilibrio entre flexibilidad y estabilidad.

|   |   |   |
|---|---|---|
|Estado del Proyecto|Acciones Permitidas sobre Clases de Entidades|¿Por qué es importante?|
|`draft`|Agregar, editar y eliminar clases.|Permite la máxima flexibilidad mientras se define el alcance inicial del proyecto.|
|`active`|Solo agregar nuevas clases.|Protege las anotaciones existentes que ya referencian a clases de entidades específicas. Eliminar o modificar una clase en uso corrompería las anotaciones y haría que los datos fueran inválidos.|
|`archived`|Ninguna modificación permitida.|Preserva el estado final del proyecto como un registro histórico inmutable, garantizando la reproducibilidad a largo plazo.|

Una vez que el proyecto y sus categorías están definidos, es hora de poblarlo con la materia prima del Machine Learning: los datos.

--------------------------------------------------------------------------------

### 2. La Materia Prima: Gestión de Datasets (El Anotador)

Con el esqueleto del proyecto listo, el **Anotador** entra en escena para preparar el corpus de texto que será anotado. La estabilidad de estos datos es fundamental para la integridad de todo el proceso.

**User Story:** "Como anotador, quiero gestionar datasets de oraciones de forma append-only, para mantener la estabilidad de los índices de línea que referencian las anotaciones."

El concepto clave aquí es **"append-only" (solo añadir)**. Una vez que una oración se añade a un dataset, su posición (número de línea) no puede cambiar. Esto es vital porque las anotaciones se vinculan a las oraciones mediante este índice. Modificar o eliminar líneas existentes rompería estas referencias, corrompiendo el trabajo realizado.

Las reglas para la gestión de datasets son claras y sencillas:

1. **Formato:** Las oraciones se almacenan en un archivo de texto plano con codificación `UTF-8`, con una oración por cada línea.
2. **Inmutabilidad Parcial:** Cuando un dataset está en estado `mutable`, solo se pueden agregar nuevas oraciones al final del archivo. Las líneas existentes **no pueden ser modificadas ni eliminadas**.
3. **Congelación:** Una vez que el dataset se considera completo, su estado cambia a `frozen`. A partir de este momento, el archivo no puede ser modificado de ninguna manera, garantizando la integridad referencial para siempre.
4. **Acceso:** Para facilitar la referencia, el sistema utiliza una numeración `1-indexada` (la primera línea es la 1, la segunda la 2, etc.) para recuperar las oraciones.

Con los volúmenes del corpus ya encuadernados y en su estante (un dataset `frozen`), nuestro bibliotecario ahora puede abrir las páginas para que el anotador comience su delicado trabajo de exégesis.

--------------------------------------------------------------------------------

### 3. El Trabajo Artesanal: El Ciclo de Anotación Manual (El Anotador)

Esta es la fase donde la inteligencia humana da forma a los datos. El **Anotador** revisa cada oración e identifica las entidades de interés, en un proceso iterativo y cuidadoso.

**User Story:** "Como anotador, quiero crear y gestionar anotaciones manuales en modo draft, para poder trabajar iterativamente antes de finalizar una versión."

El sistema está diseñado para soportar un flujo de trabajo flexible. Todas las anotaciones nuevas comienzan en un modo `draft` (borrador). Esto significa que se guardan en un archivo temporal en formato `JSONL` (JSON Lines), permitiendo al anotador guardar su progreso, hacer correcciones y tomarse descansos sin comprometerse a una versión final.

El ciclo de trabajo de anotación manual sigue estos pasos:

1. **Creación en Borrador:** El trabajo comienza en un archivo temporal `JSONL`. Este archivo es auto-contenido e incluye un encabezado con metadatos relevantes.
2. **Validación Continua:** El sistema valida continuamente dos aspectos: que cada entidad etiquetada corresponda a una posición (`offset`) válida en el texto, y que su etiqueta (ej. `PERSONA`) corresponda a una `EntityClass` definida en el proyecto. Esto previene tanto errores de indexación como el uso de etiquetas inexistentes.
3. **Guardado Iterativo:** Los cambios se guardan progresivamente en el archivo `draft`, asegurando que no se pierda el trabajo.
4. **Finalización:** Cuando el anotador considera que el trabajo está completo, "finaliza" el borrador. En este momento, el sistema convierte el archivo temporal en una **versión inmutable** con una marca de tiempo y elimina el borrador, dejando un registro histórico limpio y definitivo.

Pero el trabajo manual no es la única forma de generar anotaciones. A menudo, se pueden acelerar las cosas utilizando modelos existentes.

--------------------------------------------------------------------------------

### 4. La Aceleración: Importando Anotaciones de Modelos (El Investigador de ML)

Para acelerar el proceso o comparar resultados, el **Investigador de ML** puede utilizar modelos de NER preexistentes para generar un primer borrador de anotaciones. El sistema está preparado para gestionar estas contribuciones automáticas de manera ordenada.

**User Story:** "Como investigador de ML, quiero importar resultados de modelos de ML como fuentes de anotación separadas, para poder comparar y evaluar diferentes enfoques de NER."

El sistema trata las anotaciones de cada modelo de ML como una `fuente` de datos separada y versionada. Esto es crucial, ya que permite mantener las anotaciones manuales ("ground truth") completamente aisladas de las predicciones de un modelo `spacy-base` o `bert-large`. Esta separación facilita la comparación directa del rendimiento entre diferentes modelos o contra el trabajo manual.

Este proceso ofrece varias ventajas clave:

- **Aislamiento de Fuentes:** Cada importación de un modelo (ej. `spacy-base-v1.0`) crea una nueva fuente de anotaciones, evitando la mezcla de datos y la confusión.
- **Trazabilidad:** Los metadatos clave, como el nombre y versión del modelo, junto con sus parámetros de configuración exactos, se almacenan en el encabezado (`header`) del archivo `JSONL`, garantizando que cada experimento sea completamente reproducible en el futuro.
- **Consulta Sencilla:** La API permite listar fácilmente todas las fuentes y versiones disponibles, facilitando al investigador la navegación y comparación entre los diferentes conjuntos de anotaciones.

Con múltiples fuentes y versiones (manuales y de modelos) coexistiendo, se necesita un sistema robusto para mantener todo en orden.

--------------------------------------------------------------------------------

### 5. El Guardián del Tiempo: Versionado Automático (El Administrador de Datos)

La integridad y el historial de los datos son la principal preocupación del **Administrador de Datos**. Este rol se asegura de que cada cambio quede registrado y que el proyecto evolucione de manera controlada y auditable.

**User Story:** "Como administrador de datos, quiero que el sistema mantenga versionado automático de anotaciones, para preservar el historial y permitir comparaciones entre versiones."

Una de las "magias" del sistema es su mecanismo de versionado automático. No hay necesidad de guardar archivos manualmente con nombres como `anotaciones_final_v2_este_si.jsonl`. Cada vez que un `draft` se finaliza, ya sea manual o importado, el sistema crea automáticamente una versión inmutable y la archiva de forma segura.

Los componentes clave de este sistema de versionado son:

1. **Versiones Inmutables:** Cada versión finalizada es una "fotografía" del estado de las anotaciones en un momento preciso, identificada con una marca de tiempo (`timestamp`). Una vez creada, no puede ser modificada.
2. **El Puntero** `**latest**`**:** Para simplificar el acceso, el sistema mantiene un enlace simbólico (`symlink`) llamado `latest` que siempre apunta a la versión más reciente de una fuente de anotaciones. Esto permite a los usuarios acceder a los datos más actuales sin necesidad de conocer el `timestamp` exacto.
3. **El Manifiesto (**`**Manifest**`**):** Este es el índice maestro del proyecto. Es un archivo `manifest.json` que se puede regenerar en cualquier momento directamente desde los encabezados de los archivos `JSONL` versionados. Esta capacidad de regeneración significa que el índice nunca puede desincronizarse de los datos. Los archivos `JSONL` versionados son la única fuente de verdad, haciendo al sistema inherentemente resiliente y auto-reparable.

Con los datos perfectamente organizados y versionados, estamos listos para el paso final: ponerlos a trabajar.

--------------------------------------------------------------------------------

### 6. El Destino Final: Exportación para Entrenamiento (El Usuario del Sistema)

El objetivo final de todo este proceso es utilizar los datos anotados para entrenar un modelo de Machine Learning nuevo y más potente. Aquí es donde el **Usuario del Sistema** recoge los frutos del trabajo realizado.

**User Story:** "Como usuario del sistema, quiero exportar anotaciones a formato SpaCy, para poder entrenar modelos de ML con los datos anotados."

El `NER Backoffice API` cierra el ciclo proporcionando una funcionalidad de exportación diseñada para minimizar la fricción. El sistema puede generar un archivo `JSON` directamente compatible con las herramientas de entrenamiento de la popular librería de NLP, `SpaCy`.

Las características más importantes de este proceso de exportación son:

- **Compatibilidad Directa:** Genera un archivo en el formato nativo de `SpaCy`, eliminando la necesidad de escribir scripts de conversión y permitiendo un entrenamiento casi inmediato.
- **Exportación Eficiente (**`**sparse**`**):** El modo `sparse` exporta únicamente las oraciones que contienen anotaciones, optimizando drásticamente el tamaño del dataset de entrenamiento **sin perder la referencia al índice de línea original del dataset completo**, garantizando la trazabilidad.
- **Control de Versión:** El usuario puede especificar exactamente qué fuente (`manual`, `spacy-base`, etc.) y qué versión de las anotaciones desea exportar. Esto es fundamental para la reproducibilidad de los experimentos de ML.
- **Contexto Completo:** La exportación no solo incluye el texto y las entidades, sino también los metadatos del proyecto y las definiciones de las clases de entidades, proporcionando todo el contexto necesario para el modelo.
- **Garantía de Integridad (Round-Trip):** La exportación se genera con un formato legible (`pretty printer`) que no solo facilita la inspección humana, sino que está diseñado para garantizar un 'round-trip' perfecto: los datos exportados pueden ser leídos de nuevo por el sistema sin pérdida ni alteración de información, un sello de la robustez del sistema.

El ciclo se ha completado: de la idea a los datos, y de los datos al entrenamiento. Pero, ¿qué es lo que hace que todo este flujo sea tan confiable?

--------------------------------------------------------------------------------

### Conclusión: Los Pilares de un Sistema Robusto y Portable

Hemos viajado a través del ciclo de vida completo de un proyecto de anotación, desde la creación de su estructura hasta la exportación de datos listos para el entrenamiento. Este flujo de trabajo, fluido y seguro, se sostiene sobre tres pilares de diseño que garantizan que el `NER Backoffice API` actúe como un bibliotecario confiable y eficiente.

|   |   |   |
|---|---|---|
|Principio|Descripción Breve|Beneficio Principal para el Usuario|
|**Portabilidad Total (Git-Friendly)**|Al usar rutas relativas y archivos auto-contenidos, un proyecto entero puede ser copiado o versionado con Git.|Un proyecto puede ser compartido, respaldado o movido entre sistemas sin ninguna configuración adicional.|
|**Integridad de Datos (Round-Trip)**|El sistema valida rigurosamente los datos al leerlos y escribirlos, garantizando que la información nunca se corrompa.|Confianza total en que los datos almacenados son consistentes y precisos a lo largo del tiempo.|
|**Accesibilidad vía API**|Todo el flujo de trabajo es accesible a través de una API REST clara y consistente, con respuestas `JSON` estructuradas, códigos de estado HTTP apropiados y manejo de errores descriptivo.|Permite la fácil integración con interfaces de usuario personalizadas y otras herramientas de automatización.|

Al combinar una filosofía `file-native` con un versionado automático riguroso y una API bien definida, el sistema cumple su promesa: actuar no como un mero almacén, sino como un bibliotecario experto que preserva, organiza y entrega el conocimiento contenido en los datos anotados, listo para la próxima generación de inteligencia.