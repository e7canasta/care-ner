El fragmento describe un sistema de Reconocimiento de Entidades Nombradas (NER) que desafía la convención de software al adoptar una filosofía de diseño **"file native"** (nativo de archivos), eliminando intencionalmente el uso de una base de datos centralizada. Este enfoque innovador sacrifica la flexibilidad general para priorizar la **portabilidad radical** y una **integración perfecta con Git**, permitiendo que el proyecto entero se mueva simplemente copiando una carpeta. La robustez del sistema se fundamenta en la **inmutabilidad** de los datos base, usando archivos solo de adición (_append only_), lo que previene la corrupción masiva de anotaciones; además, el índice maestro (_manifest_) es **descartable**, ya que la verdad única reside siempre en los archivos de datos. Finalmente, toda esta estructura está optimizada para el propósito de **entrenar modelos de _machine learning_**, garantizando la calidad mediante pruebas de ciclo completo (_round trip_).

Hola y bienvenidas, bienvenidos. Hoy tenemos sobre la mesa algo que eh a primera vista parece muy técnico, es el documento de requisitos para una API de software, pero al leerlo me di cuenta de que esconde una filosofía de diseño que de verdad desafía una de las reglas de oro de la informática. El sistema es para reconocimiento de entidades nombradas o ner y su misión es ayudar a anotar texto, pero lo sorprendente es que lo hace todo sin en una base de datos. Mi primera reacción fue, "A ver, ¿cómo es posible que algo así funcione de forma robusta?"

Es que esa es la pregunta correcta, porque esa decisión es el corazón de todo el diseño. Para contextualizar rápido, el ner es esa tecnología que le permite a una máquina leer un texto e identificar cosas como Apple es una organización, Tim Cook es una persona y e Coopertino es un lugar. Es fundamental para chatbots, para motores de búsqueda, para todo. Y casi por instinto para un problema Si uno piensa, necesito una base de datos para guardar todo, las oraciones, las anotaciones. Este diseño dice básicamente, "No, gracias", y elige un camino completamente diferente.

Exacto. El documento lo llama un enfoque file native, o sea, nativo de archivos y usan una analogía que me pareció muy buena. El sistema actúa como un bibliotecario meticuloso, no tiene una bóveda mágica centralizada, que sería la base de datos, sino que organiza Todo en estanterías, en carpetas, dentro del sistema de archivos. Ahora, la analogía es bonita, pero en el mundo real las bases de datos son rápidas, manejan transacciones, controlan el acceso. No se está sacrificando todo eso por una simplicidad que, no sé, podría ser peligrosa.

Pues es el clásico debate de ingeniería, el de las compensaciones y en este caso lo que se sacrifica en flexibilidad, digamos general, se gana con creces en dos áreas que para este problema son cruciales. Porta y control de versiones. El requerimiento si lo deja clarísimo. Pensemos en la portabilidad. Recuerdo un proyecto en el que pasamos dos semanas, te juro, dos semanas de pesadilla intentando migrar una base de datos entre entornos. Fue un desastre. Cuando leí que en este sistema para mover un proyecto entero solo tienes que copiar y pegar una carpeta. Casi lloro de envidia.

O sea, todo ese dolor de cabeza de configurar usuarios, permisos, cadenas de conexión, las migraciones de esquema, Todo eso desaparece. Si tienes la carpeta, tienes el proyecto. Fin.

Exactamente. Y eso nos lleva al segundo pilar, ser amigable con Git. Git es la herramienta que usan los desarrolladores para rastrear cada cambio en el código. Es el estándar. Como este sistema almacena todo en archivos de texto como JSON L o texto plano, se integra con Git de una forma que una base de datos monolítica jamás podría. No solo versionas tu código, versionas tus datos, tus anotaciones. Todo el estado de tu proyecto vive en el mismo historial.

Claro.

Esto resuelve un problema enorme de colaboración y de reproducibilidad en la investigación. De hecho, la API se encarga desde el principio de crear la estructura de carpetas correcta como detalle al requerimiento uno. Es como si el bibliotecario no solo organizara los libros, sino que diseñara la biblioteca entera para que sea intuitiva.

¿De acuerdo? La portabilidad y la integración con Git son ventajas muy potentes. Lo veo. Pero si todos son simples archivos de texto. Mi siguiente preocupación es la integridad. ¿Qué impide que alguien por accidente abra un archivo, borre una línea en medio y y corrompa irreversiblemente todo el trabajo? La protección contra esos errores es una de las grandes razones por las que usamos bases de datos.

Haas dado en el clavo y la solución del sistema es tan simple como radical. El requerimiento dos establece una regla de oro. Los archivos que contienen las oraciones, los datasets, son append only. Solo se puede agregar información nueva al final. Nada de Editar o borrar en medio.

Espera, eso me detuvo en seco cuando lo leí. Suena increíblemente restrictivo. Si un anotador comete un error en la oración número 100, me estás diciendo que no puede corregirlo. Tiene que vivir con el error o empezar de nuevo. Parece muy poco práctico.

Lo que es fascinante aquí es que esa restricción que parece una debilidad es en realidad su mayor fortaleza en cuanto integridad. La lógica es esta. Cada anotación, cada etiqueta no se guarda junto a la oración, sino en un archivo parado que hace referencia a la oración por su número de línea. Dice, por ejemplo, la anotación X aplica la línea 15. Si permitieras que alguien borre, digamos, la línea 5, de repente la línea 15 se convierte en la 14, la 16 en la 15.

Ah,

todas, absolutamente todas las anotaciones a partir de ese punto quedarían desfasadas. Apuntarían a la oración incorrecta. Sería una corrupción de datos masiva y silenciosa.

Ya entiendo. Claro. Es como si los números de página de un libro estuvieran grabados en piedra. No puedes la página 20 sin causar un caos en todo el índice. Al ser appended only, te aseguras de que el número de línea de una oración es inmutable para siempre.

Precisamente. Y el sistema gestiona esto con un ciclo de vida. Un dataset nace en estado mutable donde puedes agregar oraciones, pero en el momento en que se decide que está listo para ser anotado, se pasa a Frozen congelado. A partir de ahí es un artefacto histórico inalterable. La base sobre la que todos trabajan es estar garantizado.

Bien, eso resuelve la integridad del texto base. Ahora, ¿qué pasa con las anotaciones en sí? El requerimiento 3 describe un flujo donde un anotador trabaja en un modo draft, un borrador. Cuando termina, finaliza su trabajo y el sistema crea una versión inmutable con una marca de tiempo. Esto me lleva al siguiente punto que me genera dudas, el versionado.

Sí, el sistema de versionado es donde se ve la elegancia de este enfoque. Como dices, cada vez que se finaliza un borrador se crea un nuevo archivo inmutable. Con el tiempo podrías tener docenas de estos archivos de versión.

Y ahí está mi duda. Si otro programa o un modelo necesita los datos más recientes, ¿cómo sabe cuál de esos cientos de archivos es el correcto? Tiene que buscar el de la marca de tiempo más nueva cada vez. Suena frágil.

La solución descrita en el requerimiento 5 es una técnica clásica pero serefectiva, un enlace simbólico, un sim. El sistema mantiene un archivo especial llamado latest, que no es un archivo real, sino un puntero que siempre apunta al archivo de la versión más reciente. Cada vez que alguien finaliza un trabajo, el sistema simplemente actualiza ese puntero latest para que apunte a nuevo archivo.

Allá veo. Así que los programas externos no necesitan saber el nombre exacto, simplemente piden leer latest y el sistema operativo los redirige. Es una abstracción muy limpia, pero y esto es una pregunta real, ¿qué pasa si un proceso está leyendo latest justo en el instante en que otro lo está actualizando. ¿No podría haber ahí una condición de carrera, una inconsistencia?

Excelente pregunta técnica. La actualización de un enlace simbólico en la mayoría de los sistemas de archivos modernos es una operación atómica. Esto significa que ocurre de una sola vez, de forma indivisible. No hay un estado intermedio en el que el enlace esté roto. O apunta la versión antigua o apunta a la nueva. Un programa que lo lea obtendrá una versión consistente, ya sea la anterior o la nueva, pero nunca una mezcla corrupta.

¿De acuerdo?

Y esto nos da a lo mejor de dos mundos, un acceso fácil a la hora a través de latest y un registro histórico perfecto e inalterable de todo el pasado.

Entendido, la atomicidad es la clave. Ahora, el sistema no solo versiona el trabajo de humanos. El requerimiento cuatro menciona que se pueden importar anotaciones de modelos de machine learning. Puedes tener una fuente manual, otra Space Base. Esto suena a que la complejidad puede dispararse. Tienes un texto base y sobre él múltiples capas de anotaciones de distintas fuentes, cada una con su propio historial de versiones. ¿No se corre el riesgo de que todo se vuelva un caos?

Se correría ese riesgo si no hubiera un mecanismo para catalogarlo todo. Y ese mecanismo es lo que el documento llama el manifest en el requerimiento 5. Piensa en el manifest catálogo central de nuestra biblioteca. Es un archivo manifest.jonjason que lleva un registro de todo. ¿Qué proyectos existen? ¿Qué datas tienen? ¿Qué fuentes de anotación hay para cada uno, es el mapa,

o sea, un índice maestro tiene sentido, pero esto me genera una nueva alarma. En mi experiencia, cuando tienes un índice maestro así, se convierte en el punto único de fallo más crítico. Si ese archivo manifest.jonjason se corrompe o se borra por accidente, has perdido todo. Se vuelve inaccesible toda la estructura.

Y aquí es donde volvemos a la belleza de la filosofía File Native y al concepto de fuente de verdad única. El requerimiento siete especifica algo crucial. El manifest es descartable.

¿Cómo

se puede regenerar en cualquier momento desde cero, simplemente escaneando los archivos de datos? Cada archivo de anotaciones, cada Jason L, lleva en su cabecera sus propios metadatos. Soy la versión tal de la fuente manual para el dataset noticias 2025. El sistema puede recorrer las carpetas, leer estas cabeceras y reconstruir el manifest.jonjason perfectamente. Un momento. ¿Me estás diciendo que el archivo que actúa como índice central de todo el sistema se puede borrar sin perder un solo dato? Eso va en contra de casi todo lo que se aprende sobre diseño de software. El índice suele ser lo más sagrado.

Exacto. En una base de datos tradicional, el índice es crítico. Si se corrompe, puedes tener problemas muy serios. Aquí la verdad no reside en el índice. La única fuente de verdad son los propios archivos de datos. El manifest es solo una conveniencia, un resumen. rápido. Esta característica hace que el sistema sea increíblemente resiliente. Mientras tengas una copia de la carpeta de datos, no has perdido nada. Puedes reconstruir todo el estado.

Eso sí que es un cambio de paradigma. La robustez no viene de proteger un punto central, sino de distribuir la verdad en los propios datos. Bien, esto me lleva al propósito final de todo esto. Tenemos datos limpios, organizados, versionados. ¿Para qué? La historia de usuario del requerimiento 6 parece ser la respuesta. Para entrenar modelos de machine learning.

Precisamente aquí es donde se cierra el círculo. Todo este esfuerzo de preparación de datos tiene como objetivo final alimentar un modelo de inteligencia artificial para que aprenda. La API proporciona una función para exportar las anotaciones a un formato que entiende una de las bibliotecas de ML más populares, que se llama Spicy. Y de nuevo, los detalles revelan la calidad del diseño.

¿A qué tipo de detalles te refieres? No es simplemente convertir un formato a otro.

Se podría hacer de forma ingenua. Pero el diseño va más allá. Por ejemplo, el requerimiento menciona que maneja anotaciones dispersas. Imagina que tienes un dataset con 10,000 oraciones, pero solo has anotado 100. Una exportación ingenua crearía un archivo masivo con 9900 oraciones vacías. Este sistema es lo suficientemente inteligente como para exportar solo las 100 oraciones que de verdad tienen anotaciones. Es mucho más eficiente.

Eso es práctico. Pero con tanta transformación de datos de un formato a otro, ¿cómo se aseguran de que No se pierde o corrompe información.

Mediante pruebas de Round Trip que se mencionan en el requerimiento 8o. Es una garantía de calidad muy importante. Consiste en hacer el viaje completo. Tomas tus datos, los exportas al formato de Spacey y luego los vuelves a importar. Al final el sistema comprueba bit a bit que lo que tienes es idéntico a con lo que empezaste.

Ah, claro.

Eso garantiza que el proceso es perfecto, sin pérdidas. Y por supuesto, todo esto se expone a través de una API Rest limpia y consistente para que otras herramientas puedan interactuar con el sistema.

Vaya, es un sistema con una coherencia interna impresionante. Si tuviera que resumirlo, diría que estamos ante un sistema para anotaciones de NR que rechaza una base de datos a propósito. Apuesta por una filosofía file native que se apoya en pilares muy claros, una portabilidad radical, un versionado robustísimo basado en la inmutabilidad y un diseño donde los archivos son la única fuente de verdad. Es una síntesis perfecta y es crucial entender que esto no es una solución universal, es una herramienta de alta precisión diseñada con una elegancia increíble para un problema muy específico del flujo de trabajo de machine learning. Sacrifica la flexibilidad de una base de datos de propósito general por una simplicidad, robustez integración perfectas con las herramientas que los desarrolladores de este campo ya usan y aman, como son Git y la línea de comandos.

Un diseño con una intención muy clara desde el principio hasta el final.

Si duda. Y me deja con una reflexión final. Este enfoque de cero base de datos funciona de maravilla para esta tarea, tan dependiente del versionado y la historia de los datos. Esto plantea una pregunta importante. En un mundo donde por defecto recurrimos a bases de datos complejas para casi cualquier problema, ¿qué otras áreas podrían beneficiarse de una solución más simple y elegante si empezáramos con un poco de disciplina a tratar al propio sistema de archivos como nuestro principal almacén de datos

