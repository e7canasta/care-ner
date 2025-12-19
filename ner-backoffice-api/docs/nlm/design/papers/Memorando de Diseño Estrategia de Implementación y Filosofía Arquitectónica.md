# Memorando de Diseño: Estrategia de Implementación y Filosofía Arquitectónica

## 1.0 Introducción: El Plan como Reflejo de la Estrategia

Un plan de implementación bien estructurado no es una simple lista de tareas; es la manifestación tangible de la estrategia de diseño, es decir, el diseño en movimiento. El orden en que se construyen los componentes de un sistema no es casual. Por el contrario, revela las prioridades arquitectónicas, las decisiones conscientes de mitigación de riesgos y el compromiso fundamental con la robustez y la mantenibilidad a largo plazo.

Para entender la importancia de este orden, consideremos qué pasaría si un equipo ansioso decidiera comenzar por las funcionalidades de anotación, que son las más visibles para el usuario. Sería un pequeño desastre controlado. Inmediatamente se preguntarían: "¿Y dónde guardamos esto? ¿A qué proyecto pertenece?". Esta simple pregunta demuestra por qué el orden de construcción es el diseño en acción. Este memorando articula la lógica detrás de nuestro plan, comenzando por los cimientos del sistema.

## 2.0 Cimientos del Sistema: Aislamiento y Robustez en la Capa de Persistencia

La construcción de cualquier estructura robusta comienza por sus cimientos. En nuestra arquitectura, esta fase inicial corresponde a la capa de persistencia: la "plomería" fundamental del sistema. Una plomería defectuosa inunda toda la casa; de igual manera, un defecto en esta capa inicial podría comprometer la integridad de toda la aplicación, por lo que su diseño y ejecución son de máxima prioridad estratégica.

La decisión de adoptar una filosofía "nativa en archivos" dicta nuestra primera acción: la creación de un contexto de almacenamiento (`JsonLStorage`) como un puerto aislado bajo los principios de la Arquitectura Hexagonal. Este aislamiento es crucial; garantiza que el núcleo de la aplicación permanezca completamente agnóstico a los detalles del sistema de archivos. La complejidad de interactuar con el disco duro, leer y escribir archivos JSONL, queda contenida y "contamina" únicamente a este componente adaptador. El resto del sistema solo interactúa con una interfaz abstracta, asegurando la intercambiabilidad y el bajo acoplamiento.

Para mitigar el riesgo inherente a la manipulación directa de archivos, hemos implementado un mecanismo de **escritura atómica**. En lugar de modificar un archivo de datos directamente, el sistema realiza los siguientes pasos:

1. Escribe todos los cambios en un nuevo archivo temporal.
2. Solo cuando la escritura se ha completado sin errores, ejecuta una operación de renombrado para reemplazar el archivo original con el temporal.

Esta técnica delega la confianza no en un software de base de datos complejo, sino en una operación fundamental, altamente optimizada y robusta del sistema operativo. Es una solución elegante que proporciona una garantía de integridad con una simplicidad notable.

Finalmente, esta capa fundamental cumple directamente con el requerimiento de **portabilidad radical** (Historia de Usuario 7). Al utilizar rutas relativas dentro del adaptador del sistema de archivos, un proyecto entero, con sus datos y configuraciones, puede ser copiado, movido o compartido como una simple carpeta, funcionando sin necesidad de reconfiguración. La portabilidad no es una característica añadida al final, sino una propiedad horneada en los cimientos del sistema. Con esta base sólida y portable establecida, podemos proceder a construir la lógica de negocio sobre ella.

## 3.0 Construcción del Núcleo: Dominios Centrales y Lógica de Negocio

Una vez asegurados los cimientos, la estrategia se enfoca en construir las "joyas de la corona" del sistema: los dominios centrales que albergan el corazón de la lógica de negocio. Siguiendo los principios de Domain-Driven Design (DDD), el orden de construcción de estos dominios es deliberado y lógico, avanzando de lo general a lo específico.

### 3.1 Contexto de Gestión de Entidades

El primer paso es definir el **vocabulario** compartido del sistema. Antes de poder realizar cualquier acción, debemos establecer el "qué". Este contexto introduce las clases de entidad (Persona, Organización, Fecha, etc.), creando el diccionario fundamental sobre el cual se construirán todas las demás reglas y comportamientos.

### 3.2 Contexto de Gestión de Proyectos

Con el vocabulario establecido, introducimos el Agregado `Project`, que actúa como un **guardián de la consistencia**. Este agregado encapsula el vocabulario y hace cumplir las reglas de negocio críticas, como la gestión del ciclo de vida del proyecto (borrador, activo, archivado). Por ejemplo, prohíbe modificaciones al esquema de un proyecto que ya está activo, cumpliendo así con los requisitos de la Historia de Usuario 1 para organizar el trabajo con reglas claras y predecibles.

### 3.3 Contexto de Dataset

De manera contraintuitiva pero estratégicamente crucial, el contexto del dataset se define _antes_ que el de anotación. Esta decisión establece una regla fundamental: el dataset de origen es **append-only** (solo se pueden añadir datos al final). Esta aparente limitación es, en realidad, una fortaleza inmensa. Garantiza que los índices de los datos sean estables. Antes de que alguien pueda anotar que "la palabra en la línea 15 es una persona", el sistema debe garantizar que **la línea 15 siempre será la línea 15**. Lo que parece una limitación es, en realidad, la mayor fortaleza para la integridad de los datos.

### 3.4 Contexto de Anotación

Finalmente, llegamos al dominio de la anotación. Aquí, el Agregado `AnnotationVersion` y su máquina de estados (borrador, finalizado) materializan la necesidad de un trabajo iterativo (Historia de Usuario 3). Un usuario puede guardar borradores, pero una vez que una versión se finaliza, se convierte en una **versión inmutable**: una "fotografía" auditable e inalterable del trabajo realizado en un momento específico.

### 3.5 Pruebas de Propiedad como Leyes Inviolables

Para garantizar la robustez de este núcleo, trascendemos las pruebas unitarias tradicionales. Mientras que una prueba unitaria verifica un ejemplo específico ("si entra A, sale B"), una prueba de propiedad verifica una ley universal. Implementamos la **propiedad de inmutabilidad** (Propiedad 11) que establece: "para cualquier versión de anotación finalizada, ninguna operación de modificación puede tener éxito". Un motor de pruebas bombardea esta ley con miles de casos aleatorios y extremos. Eleva drásticamente el nivel de confianza en la correctitud del núcleo. No estás probando un caso; estás probando la regla.

Este núcleo robusto y autocontenido está ahora listo para interactuar con su ecosistema a través de los dominios de soporte.

## 4.0 Dominios de Soporte: Resiliencia y Conectividad

Los dominios de soporte actúan como el puente entre el núcleo del sistema y el mundo exterior, gestionando el historial del proyecto, los flujos de datos y la resiliencia general del sistema.

### 4.1 Gestión de Versiones

El Contexto de Versionado actúa como el **"bibliotecario"** del proyecto, catalogando y organizando las versiones de anotación. Para satisfacer la necesidad de acceder siempre a la última versión (Historia de Usuario 5), se implementa una solución simple y elegante: un enlace simbólico llamado `latest`. Cada vez que se finaliza una nueva versión, este "acceso directo" se actualiza para apuntar al archivo más reciente. Es como darle a alguien la dirección del sitio web de la empresa, que siempre apunta a la tienda más nueva, en lugar de la dirección física que puede cambiar.

### 4.2 Resiliencia por Diseño: La Deuda Técnica Revertida

El diseño "nativo en archivos" parece incurrir en una deuda técnica al prescindir de una base de datos tradicional. Aquí es donde esa deuda percibida se paga con intereses a nuestro favor. La fuente de la verdad en nuestro sistema no reside en el manifiesto (el índice del proyecto), sino en los metadatos contenidos dentro de cada archivo de datos individual. Si el manifiesto se corrompe o se elimina accidentalmente, el sistema puede ejecutar un proceso de **regeneración del manifiesto**. Este proceso escanea todos los archivos de datos, lee sus metadatos internos y reconstruye el índice desde cero. Lo que sería una falla catastrófica en una base de datos tradicional se convierte en un inconveniente menor para nosotros.

Con la gestión de versiones y la resiliencia aseguradas, los contextos de Importación y Exportación actúan como las "rampas de entrada y salida" del sistema. Permiten la interoperabilidad con el ecosistema de Machine Learning, por ejemplo, exportando anotaciones al formato SpaCy (cumpliendo la Historia de Usuario 6). Estos dominios completan la lógica interna del sistema, preparando el escenario para exponer su funcionalidad a través de las capas externas.

## 5.0 Arquitectura Hexagonal en Acción: Orquestación y Aislamiento de Capas

La estrategia de implementación culmina en las capas externas, donde el principio de separación de responsabilidades de la Arquitectura Hexagonal se vuelve más evidente y crucial para la mantenibilidad a largo plazo.

### 5.1 La Capa de Aplicación: Orquestación sin Lógica de Negocio

La Capa de Aplicación funciona exclusivamente como un **orquestador**. No contiene ninguna regla de negocio. Su única función es coordinar las llamadas a los dominios del núcleo en la secuencia correcta. Por ejemplo, el `FinalizeVersionUseCase` actúa como un **director de orquesta** cuya partitura dicta:

1. Pedir al Contexto de Anotación que cargue el borrador.
2. Ordenar al mismo contexto que cree la versión inmutable.
3. Llamar al Contexto de Versionado para que actualice el puntero `latest`.

Esta capa conoce la secuencia de operaciones, pero no toma ninguna decisión de negocio por sí misma.

### 5.2 La Capa HTTP: Traducción y Aislamiento del Protocolo

La capa final y más delgada es la Capa HTTP. Su única responsabilidad es actuar como un simple **traductor**. Convierte peticiones web (ej. `POST` a un endpoint) en llamadas a los casos de uso correspondientes en la Capa de Aplicación, y luego traduce las respuestas de vuelta a un formato web estándar como JSON. Valida los datos de entrada para proteger al sistema, pero no realiza ninguna otra lógica.

El beneficio estratégico de esta estricta separación es inmenso. El núcleo del negocio permanece completamente agnóstico a los mecanismos de entrega. No sabe nada de HTTP, FastAPI o JSON. Esta independencia proporciona una agilidad real. Mañana, el equipo podría decidir que necesita una Interfaz de Línea de Comandos (CLI). Simplemente añadirían un nuevo "traductor" que llame a los mismos casos de uso, **sin tocar una sola línea de la lógica del núcleo**. El corazón del sistema permanece intacto y estable.

## 6.0 Conclusión y Consideraciones Futuras

El plan de implementación narra una historia coherente. Cada paso, desde la persistencia atómica en archivos hasta la delgada capa de la API, ha sido una decisión deliberada para construir un sistema que prioriza la robustez de su base para permitir la innovación segura en las capas superiores. Este enfoque define la verdadera agilidad no como la velocidad a cualquier costo, sino como la capacidad de evolucionar el sistema de forma segura, una cualidad que es un resultado directo de una estructura arquitectónica sólida.

Para guiar la evolución futura del sistema, planteamos la siguiente pregunta estratégica:

Considerando que el diseño actual depende de bloqueos de archivos, ¿cuál sería el mayor desafío técnico para permitir la anotación colaborativa? ¿Cómo tendría que evolucionar la filosofía del 'bibliotecario' (Contexto de Versionado) para convertirse en un 'controlador de tráfico aéreo' de anotaciones en este mundo nativo en archivos?