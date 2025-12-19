# Construyendo Software Como Un Edificio: Un Plan Estratégico

### Introducción: Más Allá de una Lista de Tareas

Un plan de implementación de software, a primera vista, puede parecer una simple lista de tareas técnicas. Sin embargo, es mucho más que eso: es como el plano de construcción de un edificio. Al igual que no se puede empezar a construir una casa por el tejado, el orden en la creación de software no es casual. Revela las prioridades, la estrategia para mitigar riesgos y la filosofía de los arquitectos detrás del proyecto.

Este no es solo un manual de construcción; es un viaje a la mente de los arquitectos para entender cómo cada decisión estratégica, cada pieza colocada en su justo momento, contribuye a un edificio digital que no solo se mantiene en pie, sino que está preparado para evolucionar. Este documento desglosará cada fase del plan, mostrando cómo cada "piso" se construye sobre el anterior para crear una estructura sólida y funcional. El objetivo es ver el "diseño en movimiento".

--------------------------------------------------------------------------------

## 1. Fase 1: Los Cimientos y la Plomería (La Infraestructura de Almacenamiento)

Todo gran edificio comienza con una base invisible pero fundamental. Esta primera fase es el equivalente al sótano, los cimientos y toda la plomería de la casa. Aunque no es la parte más "glamorosa" o vistosa del proyecto, es la que garantiza que, en el futuro, "toda la casa no se inunde" por un problema en su núcleo.

### 1.1. ¿Por qué empezar por lo invisible?

La estrategia es clara: mitigar los mayores riesgos desde el primer día y establecer las promesas fundamentales del sistema. Al construir una base sólida que gestiona cómo se guardan los datos, se asegura que todo lo que se construya encima tendrá un soporte confiable.

### 1.2. Los 3 Pilares de Nuestros Cimientos

Esta fase inicial nos otorga tres beneficios clave que sustentarán todo el proyecto:

- **Aislamiento (La Plomería Especializada):** Solo esta parte del sistema sabe cómo "hablar con archivos" (en este caso, archivos `JSONL`). Se compara con tener un único plomero experto en toda la obra. El resto de los constructores (las otras partes del software) no necesitan saber de tuberías; simplemente le piden al plomero que haga su trabajo. El resto de la aplicación—el corazón del negocio—no sabe ni le importa si los datos viven en archivos JSONL o en una base de datos en la nube; solo se comunica con una **interfaz abstracta**, el contrato del plomero. Esta es una idea clave de la **arquitectura hexagonal**: aislar la complejidad para que las piezas sean intercambiables.
- **Seguridad (Evitando Inundaciones):** Para evitar la corrupción de datos, el sistema utiliza la "escritura atómica". En lugar de modificar un archivo existente directamente, escribe todos los cambios en un archivo temporal nuevo. Solo cuando está 100% seguro de que la escritura fue exitosa, reemplaza el archivo original por el nuevo. Es como escribir un documento importante en una hoja nueva y solo sustituir la versión vieja al final, evitando el riesgo de dejarla a medio escribir o con errores.
- **Portabilidad (Una Casa Prefabricada):** Desde sus cimientos, el sistema se diseña para ser radicalmente portable. Al usar rutas relativas, todo el "edificio" (el proyecto completo) se puede "copiar y pegar" en una nueva ubicación sin necesidad de reconstruir o reconfigurar nada. Esto cumple directamente con la promesa de la "historia de usuario 7" y demuestra que la portabilidad no es un añadido final, sino una característica horneada en la base.

Con unos cimientos robustos y portables en su lugar, es hora de levantar la estructura principal y construir las habitaciones que le darán valor a nuestra casa.

--------------------------------------------------------------------------------

## 2. Fase 2: La Estructura y las Habitaciones (El Corazón del Negocio)

Sobre nuestros cimientos, ahora construimos las partes más importantes del sistema: las "joyas de la corona". Estas son las habitaciones donde ocurren las actividades principales, el núcleo que define el propósito del software. El orden en que se construyen estas "habitaciones" también es crucial y sigue una lógica muy clara.

### 2.1. Un Orden Lógico: De las Palabras a las Frases

La secuencia de construcción del dominio principal del negocio va de lo más abstracto a lo más concreto:

1. **El Vocabulario (Las Palabras):** Se comienza con el `Contexto de gestión de entidades`. Antes de poder realizar cualquier acción, el sistema necesita definir sus conceptos básicos, como `Persona`, `Organización` o `Fecha`. Es como crear un diccionario con todas las palabras necesarias antes de intentar escribir un libro.
2. **El Contenedor (Las Reglas de la Casa):** A continuación, se introduce el `Contexto de gestión de proyectos` y el concepto de "agregado" (`Project`). Este agregado actúa como un **guardián de la consistencia**. Su trabajo es asegurarse de que nadie rompa las reglas de negocio más importantes, como impedir que se cambie la estructura de un proyecto que ya está activo. Además, gestiona el ciclo de vida del proyecto, llevándolo por sus estados de `borrador`, `activo` y `archivado`, cumpliendo así con la necesidad de organizar el trabajo con reglas claras (historia de usuario 1).
3. **La Función Principal (El Taller de Anotación):** Finalmente, con un vocabulario y reglas claras, se construye el `Contexto de anotación`. Aquí es donde el usuario final realmente trabaja. Cumpliendo la "historia de usuario 3", este contexto le permite guardar borradores, irse a tomar un café y volver para finalizar su trabajo de forma segura, creando una versión inmutable y auditable de su labor.

### 2.2. Las Leyes Físicas del Software

Para garantizar una robustez excepcional, el diseño introduce un concepto avanzado de pruebas que va más allá de lo convencional.

Las **propiedades de correctitud** (Property-Based Testing) no son pruebas normales que verifican un solo ejemplo (si entra A, sale B). Son **leyes inviolables** del software. Se define una regla universal y luego se utiliza una herramienta para intentar romperla con miles de casos aleatorios y retorcidos. Por ejemplo, la tarea 6.7 define la siguiente ley: _"Para cualquier anotación finalizada, ninguna operación de modificación puede tener éxito"_. El sistema genera miles de anotaciones de todas las formas y tamaños, las finaliza y luego las **bombardea con intentos de edición**. Si una sola modificación tiene éxito, la ley se ha roto y la prueba falla. Con esto no se prueba un caso aislado; se prueba la **regla universal**, otorgando una confianza de otro nivel.

Ahora que el núcleo de nuestra casa es funcional y extremadamente robusto, debemos asegurarnos de que la información que entra y se gestiona dentro de él sea siempre confiable.

--------------------------------------------------------------------------------

## 3. Fase 3: Las Conexiones Internas (Integridad y Memoria Histórica)

Con el núcleo del negocio en su lugar, es hora de añadir los sistemas internos que garantizan la confianza, el orden y la memoria histórica del proyecto. Estos componentes actúan como un topógrafo que fija los límites del terreno para que nunca cambien y un bibliotecario que cataloga todo el conocimiento generado de forma impecable.

### 3.1. Protegiendo el Origen y Organizando el Historial

Dos contextos clave se encargan de esta misión, trabajando en perfecta sincronía:

|   |   |   |
|---|---|---|
|Contexto|Analogía|¿Cuál es su misión principal?|
|**Contexto de Dataset**|El Topógrafo|Asegurar que el "terreno" original (los datos) nunca cambie (`append-only`). Esto garantiza que los índices sean estables y las anotaciones siempre apunten al lugar correcto. Como dice la regla: antes de que alguien pueda anotar que 'la palabra en la línea 15 es una persona', el sistema debe garantizar que **la línea 15 siempre será la línea 15**.|
|**Contexto de Versionado**|El Bibliotecario|Catalogar cada versión finalizada, mantener un índice (`manifest`) y ofrecer un "acceso directo" (`latest`) a la versión más reciente, como una página web que siempre te lleva a la última noticia, sin importar su dirección física.|

### 3.2. Pagando la "Deuda Técnica" con Intereses

Al inicio, en la fase de cimentación, nos preguntamos si la decisión de no usar una base de datos tradicional era una "deuda técnica" peligrosa. Es en esta fase donde esa decisión no solo se justifica, sino que se revela como una de las más brillantes del diseño, pagando la "deuda" con intereses a favor del proyecto.

Si el índice del proyecto (`manifest`) se corrompe o se borra accidentalmente, no es una catástrofe. El sistema simplemente puede **escanear todos los archivos de datos, leer sus metadatos internos y reconstruir el índice desde cero**. Lo que en una base de datos sería un problema mayúsculo, aquí es un inconveniente menor. La resiliencia que se podría haber perdido se gana con creces.

Con un interior robusto, íntegro y bien organizado, nuestro edificio está listo para conectarse con el mundo exterior.

--------------------------------------------------------------------------------

## 4. Fase 4: Puertas y Ventanas (Conexión con el Exterior)

Un edificio no es una fortaleza aislada; necesita formas de interactuar con su entorno. Los contextos de `Importación` y `Exportación` son precisamente eso: las **rampas de entrada y salida** o las **puertas y ventanas** del sistema.

Su única función es actuar como puentes con el ecosistema. Permiten que los datos del proyecto salgan en formatos útiles para otras herramientas (como el formato `spaCy` para modelos de machine learning) y, de forma igualmente importante, que los datos generados por esos modelos puedan **entrar al sistema para ser revisados por humanos**.

El edificio ya es funcional y está conectado, pero ahora necesitamos una forma de que la gente pueda interactuar con él: necesitamos una fachada y un timbre.

--------------------------------------------------------------------------------

## 5. Fase 5: La Fachada y el Timbre (La Interfaz Final)

Ahora llegamos a las capas más externas, aquellas que el usuario final "ve" y "toca". Gracias al diseño meticuloso de las fases anteriores, estas capas están completamente separadas del núcleo del sistema, lo que proporciona una flexibilidad enorme.

### 5.1. El Director de Orquesta y el Traductor

Es crucial entender la diferencia entre las dos capas finales del sistema:

- **La Capa de Aplicación (El Director de Orquesta):** Esta capa **NO contiene lógica de negocio**. Su único trabajo es "orquestar", es decir, decirle a los dominios qué hacer y en qué orden. Por ejemplo, el caso de uso `FinalizeVersionUseCase` tiene una partitura clara: 1) pedir al contexto de anotación que cargue el borrador, 2) ordenarle que cree la versión inmutable y 3) llamar al contexto de versionado para que actualice el puntero `latest`. No toma decisiones, solo conoce la secuencia.
- **La Capa HTTP (El Traductor):** Esta es la capa más delgada y externa. Su trabajo es ser un simple "traductor". Recibe una petición web (de un navegador), la traduce en una llamada al "director de orquesta" (el caso de uso correspondiente) y luego traduce la respuesta de vuelta a un formato que el navegador entienda (JSON). Es un simple intermediario.

### 5.2. La Ventaja de la Separación

El beneficio más importante de esta arquitectura es la flexibilidad. El núcleo del negocio es completamente agnóstico: no sabe nada de HTTP, JSON o navegadores. Si en el futuro se necesita una nueva forma de interactuar con el sistema (como una interfaz de línea de comandos), solo se necesita construir un nuevo "traductor". No habría que tocar ni una sola línea del "director de orquesta" o del "corazón" del sistema. El núcleo permanece intacto y estable.

--------------------------------------------------------------------------------

## 6. Conclusión: La Verdadera Agilidad es una Buena Estructura

Hemos completado el recorrido, desde los cimientos invisibles de la portabilidad hasta la fachada final que se comunica con el mundo. Este viaje demuestra que un buen plan de implementación cuenta una historia coherente: la de un sistema que prioriza la robustez de su base para poder innovar con seguridad en las capas superiores. Cada paso fue una decisión deliberada para construir un edificio sólido y preparado para el futuro.

La reflexión final es clara: la verdadera agilidad no es la velocidad a cualquier costo, sino tener una estructura sólida que te permita cambiar de forma segura y sin miedo a que todo se desmorone.

### 6.1. Para Pensar: El Siguiente Desafío

Con este diseño en mente, el siguiente horizonte de evolución presenta un reto fascinante. Te invitamos a reflexionar sobre esta pregunta:

Considerando el diseño actual, ¿cómo evolucionaría este 'edificio' para permitir la 'anotación colaborativa'? ¿Cuál sería el mayor desafío para que varios usuarios editen simultáneamente, y cómo tendría que evolucionar la filosofía del 'Bibliotecario' para convertirse, quizás, en un **controlador de tráfico aéreo de anotaciones**?