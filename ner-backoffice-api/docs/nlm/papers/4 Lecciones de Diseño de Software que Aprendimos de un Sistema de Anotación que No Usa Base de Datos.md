# 4 Lecciones de Diseño de Software que Aprendimos de un Sistema de Anotación que No Usa Base de Datos

En el desarrollo de software y la ciencia de datos, existe una suposición casi instintiva: cualquier sistema que gestione datos de forma seria necesita una base de datos tradicional. Ya sea SQL o NoSQL, la base de datos se percibe como el pilar central para garantizar la consistencia, las relaciones y la durabilidad de la información. Esta suposición a menudo nos lleva a introducir capas de complejidad, dependencias y sobrecarga de configuración desde el inicio de un proyecto.

Pero, ¿qué pasaría si desafiamos esa idea? ¿Qué lecciones podríamos aprender de un sistema diseñado deliberadamente para evitar una base de datos, tratando al sistema de archivos como su única y absoluta fuente de verdad? Al analizar los requisitos de un sistema de anotación para Reconocimiento de Entidades Nombradas (NER), descubrimos una filosofía de diseño "file-native" que ofrece lecciones sorprendentemente poderosas.

Este artículo explora cuatro principios clave de diseño de software derivados de este enfoque, demostrando cómo una arquitectura más simple puede, en muchos casos, ser más robusta, portable y transparente.

### **1. El sistema de archivos como única fuente de verdad**

La filosofía central de este sistema es actuar como un "bibliotecario" que utiliza el sistema de archivos como su fuente de verdad única. En lugar de sincronizar datos entre una base de datos y archivos, el sistema elimina por completo la base de datos. La estructura de los datos es la estructura de los directorios.

En este modelo, cada proyecto de anotación es un directorio. Dentro, los conjuntos de datos son archivos de texto plano (`.txt`), y las anotaciones se organizan en subdirectorios que reflejan su origen (`Source`), como `manual/` o `spacy-base/`. Cada conjunto de anotaciones finalizado se materializa como un archivo JSON Lines (`.jsonl`) versionado con una marca de tiempo. Esta organización directa elimina la necesidad de una capa de abstracción de base de datos, reduciendo la complejidad. El impacto es inmediato: el sistema tiene menos dependencias, es más fácil de depurar y cualquier persona puede entender la estructura de los datos sin herramientas especializadas. Este enfoque intercambia el poder de consulta ad-hoc de una base de datos SQL por una transparencia absoluta y herramientas sin dependencias. Para un sistema centrado en el versionado y el procesamiento por lotes sobre uniones complejas, esta es una compensación ganadora.

### **2. Diseñando para ser "git-friendly" y ultra-portable**

Este compromiso con el sistema de archivos como única fuente de verdad (Lección 1) desbloquea de forma natural la característica más potente del sistema: la portabilidad extrema. El sistema fue explícitamente diseñado para ser "git-friendly, portable y auto-contenido", convirtiendo estas cualidades en características fundamentales en lugar de ideas de último momento.

Los beneficios prácticos son enormes. Para respaldar un proyecto completo, un usuario solo necesita copiar su directorio. Para restaurarlo, simplemente se pega en otro lugar, y el sistema funciona de inmediato, sin configuración adicional. Todo el historial de un proyecto —datos, anotaciones y metadatos— puede ser versionado de forma nativa con Git. Esto permite una colaboración, revisión y experimentación sin fricciones. La filosofía queda clara en sus requisitos:

Como desarrollador, quiero que el sistema sea completamente portable y git-friendly, para poder versionar proyectos completos y compartirlos fácilmente.

### **3. La inmutabilidad como pilar de la confianza en los datos**

Para los flujos de trabajo de Machine Learning, la reproducibilidad es fundamental. Este sistema eleva la confianza en los datos mediante la aplicación de reglas estrictas de inmutabilidad en puntos críticos del ciclo de vida de los datos.

Dos patrones de diseño destacan esta estrategia:

- **Los datasets son** `**append-only**`**:** Una vez que se agrega una oración a un conjunto de datos, no se puede modificar. Modificar una línea de texto en medio de un archivo corrompería silenciosamente todas las anotaciones posteriores que referencian números de línea, un fallo catastrófico para la integridad de los datos en ML. Al permitir solo adiciones al final del archivo, el sistema garantiza que los índices de línea permanezcan estables y consistentes para siempre.
- **Las anotaciones finalizadas se convierten en versiones inmutables:** Mientras un anotador trabaja, sus ediciones se guardan en un archivo `draft` temporal. Sin embargo, una vez que se finaliza el trabajo, el sistema transiciona ese borrador a una `versión inmutable` permanente, nombrada con una marca de tiempo. Esta versión ya no puede ser alterada, preservando una instantánea histórica precisa del trabajo en un momento dado.

Este enfoque previene la corrupción accidental de datos y garantiza que cualquier análisis o entrenamiento de modelo pueda reproducirse con exactitud utilizando una versión de datos específica e inmutable.

### **4. Metadatos auto-contenidos para una máxima independencia**

Si bien la portabilidad (Lección 2) y la inmutabilidad (Lección 3) ya están establecidas, el patrón de diseño más elegante del sistema radica en cómo gestiona los metadatos sin un registro central. En lugar de una tabla de base de datos, los metadatos cruciales de cada conjunto de anotaciones (la fuente, la versión del modelo, etc.) se almacenan directamente en un encabezado `_meta` dentro de su propio archivo JSONL.

Cada archivo de anotación es, por lo tanto, auto-descriptivo. El archivo `manifest` central, que proporciona un índice de todas las versiones, no es una fuente de verdad, sino una caché. El sistema lo reconstruye bajo demanda escaneando la estructura de directorios del proyecto y leyendo el encabezado `_meta` de cada archivo de anotación. Esto garantiza que el manifiesto nunca pueda desincronizarse con los datos reales en el disco. Una base de datos centralizaría los metadatos, creando un único punto de fallo y un acoplamiento estrecho entre los archivos de datos y el estado de la base de datos. Al incrustar los metadatos, cada archivo de anotación se convierte en un artefacto autosuficiente y resiliente.

La elegancia de esta filosofía "file-native" se culmina con el uso de enlaces simbólicos (`symlinks`). Cuando se crea una nueva versión, el sistema simplemente actualiza un symlink llamado `latest` para que apunte al archivo de la nueva versión. Esta simple operación a nivel del sistema operativo cumple la función de una bandera o una consulta compleja en una base de datos, identificando la versión más actual de forma atómica y eficiente.

### Conclusión: ¿Cuándo Menos es Más?

Al adoptar el sistema de archivos como una fuente de verdad transaccional, diseñar para el control de versiones desde el primer día, imponer la inmutabilidad para garantizar la reproducibilidad y hacer que los archivos de datos sean autodescriptivos, este sistema demuestra una poderosa alternativa a las arquitecturas centradas en bases de datos. El resultado es un sistema más robusto, transparente y fácil de gestionar.

En tu próximo proyecto, antes de elegir una base de datos, pregúntate: ¿podría el sistema de archivos ser suficiente y, quizás, incluso superior?