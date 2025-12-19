# Informe de Arquitectura: Análisis Estratégico del Diseño del Sistema

## 1. Introducción al Diseño Estratégico

Este informe de arquitectura deconstruye el plan de implementación del sistema, no como una mera lista de tareas, sino como la manifestación del "diseño en movimiento". El análisis revela cómo los pilares arquitectónicos seleccionados —Arquitectura Hexagonal, Diseño Guiado por Dominio (DDD) y una filosofía nativa en archivos— colaboran para forjar un sistema resiliente, portable y mantenible desde sus cimientos. El argumento central es que el orden secuencial de la implementación no es casual; por el contrario, expone las prioridades estratégicas y las decisiones de mitigación de riesgos tomadas desde el inicio del proyecto. Este informe explora dicha estrategia, comenzando por la capa más fundamental: la "plomería" del sistema.

## 2. La Filosofía Fundacional: Nativismo de Archivos y Portabilidad Radical

La decisión de iniciar el desarrollo con el `Contexto de Almacenamiento` constituye una declaración de principios arquitectónicos. Esta sección analiza los cimientos del sistema, explicando por qué esta "plomería" es la primera y más crítica pieza a construir para prevenir fallos sistémicos a futuro.

El servicio `JasonLellStorage` y su `FileSystemAdapter` representan la primera y más crítica aplicación del patrón de Arquitectura Hexagonal. Esta decisión de diseño aísla por completo el conocimiento del sistema de archivos, garantizando que el resto de la aplicación interactúe únicamente con una interfaz abstracta. Así, la filosofía nativa en archivos se convierte en un detalle de implementación conectable, no en una restricción sistémica, protegiendo al núcleo de dominio que se construirá sobre esta base.

Para mitigar el riesgo de corrupción de datos, el diseño implementa un mecanismo de "escritura atómica". En lugar de modificar archivos existentes, el sistema escribe los cambios en un archivo temporal. Solo tras una escritura exitosa, se renombra el archivo temporal para reemplazar al original. Este es un calculado trade-off arquitectónico: se desplaza la confianza desde un software complejo a nivel de aplicación (una base de datos) a una operación altamente fiable y probada a nivel de sistema operativo (el renombramiento de archivos), constituyendo una estrategia deliberada de mitigación de riesgos.

Finalmente, el uso de rutas relativas dentro del `FileSystemAdapter` implementa directamente el requisito de "portabilidad radical" (Historia de Usuario 7). Esta decisión asegura que la portabilidad sea una característica horneada en el núcleo desde el día uno, no un añadido posterior. Sobre esta robusta y portable plomería se pueden construir con confianza las "joyas de la corona": la lógica de negocio.

## 3. El Núcleo de Negocio: Diseño Guiado por Dominio (DDD) en Acción

El núcleo de dominio es el corazón del sistema, donde residen y se protegen las reglas y la lógica de negocio. Esta sección deconstruye cómo los patrones de Diseño Guiado por Dominio (DDD) se utilizan para blindar la consistencia y la integridad de los datos, creando un motor de negocio autocontenido y robusto.

### 3.1. Vocabulario y Guardianes de la Consistencia: Los Agregados

La construcción del dominio sigue una secuencia que demuestra un enfoque disciplinado y basado en principios. Se comienza con el `Contexto de Gestión de Entidades`, que establece el `Lenguaje Ubicuo` del proyecto. Este contexto funciona como el "diccionario" que define el vocabulario fundamental (`Persona`, `Organización`) antes de que se construyan lógicas más complejas.

Una vez establecido el lenguaje, se introduce el Agregado `Project` dentro del `Contexto de Gestión de Proyectos`. Un Agregado es un "guardián de la consistencia" o, con mayor precisión técnica, una **frontera de consistencia transaccional**. Agrupa objetos de dominio para que sean tratados como una sola unidad atómica, impidiendo que el sistema entre en un estado inválido. El Agregado `Project` hace cumplir reglas inviolables, como la que impide cambiar el esquema de un proyecto activo (cumpliendo la Historia de Usuario 1).

Posteriormente, se introduce el Agregado `AnnotationVersion` para materializar el proceso de trabajo del anotador. Este Agregado implementa una máquina de estados (`borrador`, `finalizado`) que permite un flujo de trabajo iterativo (Historia de Usuario 3). Al finalizar, el Agregado garantiza la creación de una versión inmutable y auditable, una fotografía fiel del estado de las anotaciones.

### 3.2. Garantías de Integridad: Pruebas de Propiedad

Para asegurar que las reglas de negocio encapsuladas en los Agregados sean verdaderamente inviolables, el diseño introduce las "pruebas de propiedad" (property-based testing). A diferencia de las pruebas unitarias tradicionales que verifican un ejemplo, las pruebas de propiedad definen una "ley inviolable" y utilizan herramientas automatizadas para intentar romperla con miles de casos de prueba aleatorios y complejos.

Un ejemplo concreto es la prueba para la inmutabilidad de la finalización (Tarea 6.7). La "ley" que se define es: **"para cualquier versión de anotación finalizada, ninguna operación de modificación puede tener éxito"**. La prueba genera automáticamente innumerables versiones, las finaliza y las bombardea con intentos de edición. Si una sola modificación tiene éxito, la prueba falla. Este enfoque valida la regla en sí misma, proporcionando un nivel de confianza superior en la robustez del sistema.

Con un núcleo de negocio autocontenido y validado, el sistema necesita dominios de soporte que lo conecten de manera segura y resiliente con sus fuentes de datos y su ecosistema.

## 4. Dominios de Soporte: Resiliencia e Interoperabilidad

Los dominios de soporte son componentes que, sin ser el núcleo del negocio, resultan esenciales para asegurar la integridad de los datos de entrada, la resiliencia sistémica y la conexión del proyecto con el mundo exterior. Actúan como los sistemas de apoyo vitales que permiten al núcleo funcionar de manera fiable.

### 4.1. Integridad del Dataset de Origen

La implementación del `Contexto de Dataset` (Tarea 5) antes que el `Contexto de Anotación` (Tarea 6) es una decisión estratégica contraintuitiva. La arquitectura establece una regla de negocio fundamental: el dataset de origen es `append-only`. Esta decisión no solo garantiza la estabilidad de los índices requerida por la Historia de Usuario 2, sino que, fundamentalmente, mitiga el riesgo catastrófico de la **corrupción silenciosa**, donde las anotaciones podrían, con el tiempo, apuntar a datos completamente diferentes sin que nadie se diera cuenta.

### 4.2. Versionado y Resiliencia del Sistema

El `Contexto de Versionado` actúa como el "bibliotecario" del sistema. Una solución elegante para proveer acceso a la versión más reciente (Historia de Usuario 5) es el uso de un enlace simbólico `latest`. Cada vez que una nueva versión se finaliza, este "acceso directo" se actualiza atómicamente, permitiendo que los sistemas externos soliciten la última versión sin conocer su identificador específico.

Es aquí donde el diseño paga la "deuda técnica" de no usar una base de datos, y lo hace con intereses a su favor. La arquitectura establece que la fuente de la verdad no es el índice central (`manifest`), sino los metadatos embebidos en cada archivo de anotación. Si el `manifest` se corrompe, el sistema puede regenerarlo desde cero escaneando los archivos de datos. Este diseño transforma lo que sería una catástrofe en un sistema de base de datos tradicional (un índice central corrupto) en un inconveniente recuperable, demostrando una forma de resiliencia superior para este modo de fallo específico.

### 4.3. Puentes al Ecosistema

Finalmente, los contextos de `Importación` y `Exportación` funcionan como las "rampas de entrada y salida" del sistema. Estos dominios actúan como puentes, permitiendo la interoperabilidad con el ecosistema de machine learning y cumpliendo requisitos específicos como la exportación de datos a formatos compatibles con modelos (Historia de Usuario 6).

Con la lógica interna y sus soportes firmemente establecidos, el siguiente paso es exponer esta funcionalidad al mundo exterior de una manera controlada y desacoplada.

## 5. La Arquitectura Hexagonal: Separación de Responsabilidades por Capas

El valor estratégico de la Arquitectura Hexagonal reside en su capacidad para proteger el núcleo de negocio de los detalles del mundo exterior. Su objetivo es permitir la flexibilidad y la capacidad de "cambiar de opinión en el futuro sin demoler la casa", asegurando que el corazón del sistema permanezca intacto y estable.

### 5.1. La Capa de Aplicación: El Orquestador

La `Capa de Aplicación` (Tarea 10) tiene una responsabilidad única: traducir la intención del usuario en una secuencia de interacciones con el dominio. Es fundamental entender que esta capa **no contiene reglas de negocio**. Su rol es encapsular un único proceso de negocio, coordinando múltiples Agregados de dominio para cumplirlo. El `FinalizeVersionUseCase`, por ejemplo, orquesta la secuencia (cargar borrador, crear versión inmutable, actualizar `latest`), pero delega la ejecución de cada paso a los contextos de dominio correspondientes.

### 5.2. La Capa de Adaptadores: El Traductor HTTP

La `Capa HTTP` (implementada con FastAPI) es la capa más externa y delgada. Su responsabilidad se limita estrictamente a la traducción de protocolos y la delegación de control a la capa de aplicación. Convierte peticiones web en llamadas a los casos de uso y traduce las respuestas del sistema de vuelta a un formato como JSON.

La separación entre estas dos capas es crítica, pues garantiza que el núcleo de negocio y la lógica de orquestación sean completamente agnósticos a la tecnología de entrega. No saben nada de HTTP o JSON. Esto significa que la adición de una nueva interfaz, como una herramienta de línea de comandos (CLI), se lograría creando un nuevo adaptador sin modificar una sola línea del núcleo.

## 6. Síntesis Estratégica: El Diseño como Hoja de Ruta Coherente

El recorrido a través del plan de implementación revela una historia coherente y deliberada. Cada decisión de secuenciación ha sido un paso estratégico para construir un sistema donde la robustez y la flexibilidad no son objetivos contrapuestos, sino consecuencias de un diseño intencional.

La progresión lógica del plan se resume en cuatro etapas estratégicas:

1. **Cimientos Resilientes:** Se estableció la portabilidad y la resiliencia a nivel de archivo como el principio no negociable del sistema, mitigando riesgos de corrupción y dependencia tecnológica desde la primera línea de código.
2. **Núcleo de Negocio Protegido:** Se forjó un núcleo de negocio autocontenido y validado por pruebas de propiedad, donde las reglas de negocio están protegidas por límites transaccionales claros (Agregados de DDD).
3. **Soporte y Resiliencia Superior:** Se implementaron dominios de soporte que garantizan la integridad de los datos de origen y ofrecen una forma superior de resiliencia ante fallos de indexación en comparación con sistemas tradicionales.
4. **Exposición Controlada:** Se expuso la funcionalidad del sistema mediante capas desacopladas, aislando el núcleo para permitir la evolución futura de las interfaces sin impacto en la lógica de negocio.

En última instancia, este diseño argumenta que la verdadera agilidad no es la velocidad a cualquier costo, sino una estructura sólida que permite cambiar de forma segura y sin miedo.

## 7. Consideraciones para la Evolución Futura

El diseño actual proporciona una base excepcionalmente sólida para la funcionalidad descrita. Sin embargo, la evolución futura hacia la anotación colaborativa presenta un desafío técnico que redefine uno de los supuestos centrales del sistema y nos lleva a plantear una pregunta clave:

Considerando que el diseño actual depende de bloqueos de archivos, ¿cuál sería el mayor desafío técnico para permitir que varios usuarios editen anotaciones simultáneamente? ¿Cómo tendría que evolucionar la filosofía del "bibliotecario" para convertirse en un "controlador de tráfico aéreo" de anotaciones en este mundo nativo en archivos?

La respuesta a esta pregunta guiará la siguiente fase de la evolución arquitectónica de este sistema.