# Entendiendo el NER Backoffice API: Conceptos Fundamentales

### **Introducción: Su Bibliotecario Personal de Datos**

Piense en el sistema NER Backoffice API como un bibliotecario altamente especializado. No escribe los libros (los datos), pero se encarga de una tarea crucial: almacenar, organizar, versionar y recuperar de manera experta todas las notas y resaltados (las anotaciones) que se hacen sobre esos libros.

Este sistema está diseñado intencionadamente para ser `file-native` (no utiliza una base de datos), `git-friendly` (fácil de versionar con Git) y `portable`. Esta simplicidad permite que proyectos completos de anotación sean autónomos y fáciles de compartir.

El propósito de este documento es explicar claramente los cuatro bloques de construcción fundamentales que hacen funcionar a este "bibliotecario" de datos, prestando especial atención a cómo su diseño garantiza la integridad y la reproducibilidad del trabajo.

--------------------------------------------------------------------------------

### **1. Los Componentes Clave: Las Fichas de la Biblioteca**

El sistema se organiza en torno a cuatro conceptos primarios que trabajan en conjunto. Un patrón de diseño clave que observará es su sofisticado manejo de ciclos de vida: los componentes a menudo comienzan en un estado mutable o de "borrador" y luego se finalizan en versiones inmutables para garantizar la integridad y el versionado de los datos.

#### **1.1. Proyecto: La Carpeta de Investigación**

Un **Proyecto** es el contenedor principal para una tarea específica de Reconocimiento de Entidades Nombradas (NER). Es el "agregado raíz" que engloba todos los demás componentes.

Piense en un **Proyecto** como una carpeta de investigación para un trabajo específico. Contiene todo lo que necesita: las reglas (qué tipo de entidades buscar), los documentos en bruto y todas las notas y resaltados que usted y su equipo han hecho.

Cada proyecto define su propio conjunto de `EntityClass` (clases de entidades), como "persona", "organización" o "lugar". Estas clases actúan como las "reglas de anotación" que guían el trabajo. Para garantizar la consistencia, un proyecto tiene estados de ciclo de vida (`draft`, `active`, `archived`) que determinan si estas reglas pueden modificarse, proporcionando un control estricto sobre la definición de la tarea a medida que madura.

#### **1.2. Dataset: El Material de Lectura**

Un **Dataset** es la colección de oraciones en bruto (el corpus) que serán analizadas y anotadas. Se almacena como un simple archivo de texto, con una oración por cada línea.

El diseño de los datasets tiene una característica fundamental: para garantizar la integridad de las referencias, pasan de un estado `mutable` a uno `frozen`. Mientras es `mutable`, se pueden añadir nuevas oraciones. Una vez finalizado, se vuelve `frozen` y `append-only` (solo se puede agregar contenido al final). Este mecanismo de estados es lo que garantiza que los números de línea nunca cambien, proporcionando una referencia estable y permanente para cada anotación.

Un **Dataset** es como las páginas de un libro que ha decidido analizar. Para evitar confusiones, una vez que una página está en el libro, su número nunca cambia. Puede agregar nuevas páginas al final, pero las existentes permanecen fijas para que sus notas siempre apunten al lugar correcto.

#### **1.3. Anotación: El Resaltado Inteligente**

Una **Anotación** es la unidad central de trabajo. No es solo un resaltado, sino un registro preciso que identifica una entidad mediante sus `offsets` (posiciones de caracteres de inicio y fin) dentro de una oración, vinculándola a una `EntityClass` específica.

El proceso de anotación está diseñado para ser robusto y versionable. El trabajo no se modifica directamente, sino que se realiza en un archivo `draft` (borrador) temporal. Una vez que el trabajo está completo y revisado, este borrador se _finaliza_, creando una **versión inmutable** y con marca de tiempo del conjunto de anotaciones. Este ciclo de vida `draft` -> `versión final` es crucial, ya que protege el historial del trabajo y garantiza que las versiones finalizadas nunca puedan alterarse accidentalmente.

Si el dataset es el libro, anotar es un proceso de dos pasos. Primero, usa un lápiz para hacer sus resaltados en borrador (`draft`). Cuando está seguro de su trabajo, lo repasa con tinta permanente, creando una versión final (`immutable version`) que queda registrada para siempre.

#### **1.4. Fuente (Source): ¿Quién Hizo la Anotación?**

Una **Fuente** define el origen de un conjunto de anotaciones versionadas. Cuando se finaliza un `draft` de anotaciones, la versión inmutable resultante se atribuye a una fuente específica. Esta es una de las capacidades más potentes del sistema, ya que permite que un mismo dataset tenga múltiples capas de anotaciones paralelas, cada una proveniente de una fuente diferente.

Los tres tipos de fuentes más importantes son:

- **Manual:** Realizada por una persona, ideal para crear datos de alta calidad o "verdad fundamental" (_ground truth_).
- **Modelo de ML (p. ej.,** `**spacy-base**`**):** Generada por un algoritmo, útil para comparar el rendimiento de un modelo contra las anotaciones manuales.
- **Consenso:** Una versión combinada o validada, que representa el acuerdo entre múltiples fuentes (por ejemplo, varios anotadores humanos).

Una **Fuente** le dice quién hizo el resaltado en el libro. ¿Fue el investigador experto (manual), un asistente de IA (modelo de ML) o una versión final acordada por todo el equipo (consenso)? El sistema mantiene sus notas separadas para que pueda compararlas fácilmente.

Comprender estos componentes individuales es el primer paso. Ahora veamos cómo interactúan en un flujo de trabajo práctico.

--------------------------------------------------------------------------------

### **2. Poniéndolo Todo Junto: Un Flujo de Trabajo Típico**

Para comenzar un nuevo trabajo, primero se crea un **Proyecto** para "Identificar Empresas en Noticias Financieras". Luego, se carga un **Dataset** con 1000 titulares de noticias. A continuación, usted y su colega crean dos conjuntos de **Anotaciones** en modo _draft_. Una vez que el trabajo está revisado, _finalizan_ sus drafts, creando dos **versiones** inmutables bajo las **Fuentes** `manual` "anotador-A" y "anotador-B". Finalmente, importa las anotaciones generadas por un modelo de Machine Learning como una tercera **Fuente** para comparar los resultados de la IA con el trabajo humano.

La siguiente tabla resume estos conceptos para una referencia rápida:

|   |   |   |
|---|---|---|
|Concepto|Analogía de la Biblioteca|Propósito Principal|
|**Proyecto**|La Carpeta de Investigación|Organizar todo el trabajo para una tarea específica.|
|**Dataset**|Las Páginas del Libro|Contener el texto en bruto que se va a analizar.|
|**Anotación**|El Resaltado en la Página|Marcar una entidad específica con sus `offsets` exactos.|
|**Fuente**|El Autor del Resaltado|Identificar el origen de un conjunto de anotaciones versionadas.|

Esta estructura proporciona una claridad y flexibilidad excepcionales, permitiendo gestionar tareas de anotación complejas de manera ordenada y sistemática.

--------------------------------------------------------------------------------

### **3. Conclusión: Simplicidad y Portabilidad por Diseño**

El sistema de NER Backoffice API se fundamenta en cuatro conceptos claros: **Proyecto**, **Dataset**, **Anotación** y **Fuente**. Juntos, forman un marco de trabajo lógico y potente para la gestión de datos de entrenamiento. La filosofía del sistema es ser intencionadamente simple, `file-native` y `git-friendly`.

Este enfoque ofrece un beneficio clave para el usuario, pero no es magia. La portabilidad se logra a través de una decisión técnica fundamental: cada archivo de datos contiene sus propios metadatos en **cabeceras** `**JSONL**` **autocontenidas**, que actúan como la "fuente de verdad única". Esto significa que cada proyecto es completamente autónomo y los índices se pueden reconstruir en cualquier momento. Gracias a este diseño, es trivialmente fácil respaldar, versionar con Git y compartir proyectos enteros con otros colaboradores, todo sin la necesidad de configurar o mantener una base de datos compleja.