# Vectorización y RAG

Cómo el asistente encuentra en los libros la información que luego usa Claude. Todos los números y gráficas salen del índice del proyecto (`python -m eval.explicar_rag`).

## El recorrido completo

```mermaid
flowchart TD
  subgraph Preparacion[Preparación, una sola vez]
    L[Libros] --> F[Fragmentos] --> V[Ventanas]
    V --> E[Modelo de embeddings] --> I[(Índice)]
  end
  subgraph Consulta[En cada consulta]
    Q[Pregunta] --> QV[Vector de la pregunta] --> S[Similitud coseno]
    Q --> B[BM25 por palabras]
    S --> R[Fusión RRF]
    B --> R
    R --> U{Supera el umbral}
    U -- no --> X[Fuera de alcance]
    U -- sí --> C[Claude con los fragmentos] --> VC[Validación de citas] --> A[Respuesta]
  end
  I --> S
  I --> B
```

## 1. Fragmentar los libros

Cada capítulo se divide en fragmentos de hasta 550 palabras con un solape de 70, sin cruzar capítulos, para que cada cita apunte a uno solo.

| Elemento | Valor |
| --- | --- |
| Fragmentos | 447 |
| Palabras por fragmento (mínimo / media / máximo) | 103 / 538 / 550 |
| Capítulos | 21 |

![Tamaño de los fragmentos](informe/graficas/rag_tamano.png)

![Fragmentos por capítulo](informe/graficas/rag_capitulos.png)

## 2. Dividir en ventanas

El modelo de embeddings solo lee 128 tokens. Por eso cada fragmento se parte en ventanas de 80 palabras que avanzan de 60 en 60: en total, **3942 ventanas**.

![Ventanas por fragmento](informe/graficas/rag_ventanas_por_fragmento.png)

## 3. Convertir texto en vectores

El modelo local `paraphrase-multilingual-MiniLM-L12-v2` convierte cada ventana en un vector de **384 números** con longitud 1. Textos de significado parecido quedan cerca. El índice guarda una matriz de 3942 × 384.

Ejemplo, la pregunta «¿Qué es few-shot prompting?»:

![Componentes de un vector](informe/graficas/rag_vector.png)

Cada componente por separado no tiene un significado legible; importa el conjunto.

## 4. Mapas de parecido

![Mapa de la vectorización](informe/graficas/vectores_mapa.png)

El mapa anterior reduce los vectores a 2 dimensiones y pierde la mayor parte de la información; los mapas de calor usan los vectores completos.

![Parecido entre capítulos](informe/graficas/rag_calor_capitulos.png)

La escala de este mapa no empieza en cero: todos los capítulos se parecen bastante y el color solo resalta las diferencias entre ellos. La diagonal es cada capítulo consigo mismo.

![Parecido entre preguntas y capítulos](informe/graficas/rag_calor_preguntas.png)

| Código | Pregunta | Capítulo esperado |
| --- | --- | --- |
| P1 | ¿Por qué conviene incluir ejemplos dentro de un prompt? | Prompts 5 |
| P2 | ¿Cómo predice un modelo de lenguaje el siguiente token? | Prompts 2 |
| P3 | ¿Qué cambia al pasar de modelos de completado a modelos de chat? | Prompts 3 |
| P4 | ¿Cómo se ordenan los elementos al ensamblar un prompt? | Prompts 6 |
| P5 | ¿Para qué sirven las probabilidades logarítmicas de una respuesta? | Prompts 7 |
| P6 | ¿Cómo usa herramientas un agente conversacional? | Prompts 8 |
| P7 | ¿Cuándo conviene dividir una tarea en un flujo de varios pasos? | Prompts 9 |
| P8 | ¿En qué se diferencian la evaluación offline y la online? | Prompts 4, 10 |
| P9 | ¿Qué etapas tiene una canalización de procesamiento de lenguaje natural? | PLN 2 |
| P10 | ¿Qué es la representación de bolsa de palabras? | PLN 3 |
| P11 | ¿Cómo se entrena un clasificador de textos con pocos datos etiquetados? | PLN 4 |
| P12 | ¿Cómo se reconocen entidades nombradas en un documento? | PLN 5 |

## 5. Buscar: similitud coseno

La similitud coseno es el producto de dos vectores de longitud 1. Un fragmento toma el valor de su **mejor ventana**.

![Similitud por ventana](informe/graficas/rag_ventanas.png)

## 6. Combinar con BM25 (búsqueda híbrida)

BM25 puntúa las palabras que coinciden, dando más peso a las poco comunes. Las dos listas se unen con *Reciprocal Rank Fusion*: cada una aporta 1 / (60 + puesto), considerando los 30 primeros. Para «¿Qué es few-shot prompting?» se eligen 8 fragmentos:

| Puesto | Origen | Similitud | Puesto vectores | Puesto BM25 | Puntaje RRF |
| --- | --- | --- | --- | --- | --- |
| 1 | Prompts cap. 5 | 0.693 | 2 | 1 | 0.0325 |
| 2 | Prompts cap. 7 | 0.542 | 8 | 3 | 0.0306 |
| 3 | Prompts cap. 1 | 0.479 | 14 | 2 | 0.0296 |
| 4 | Prompts cap. 8 | 0.434 | 26 | 5 | 0.0270 |
| 5 | Prompts cap. 5 | 0.694 | 1 | — | 0.0164 |
| 6 | Prompts cap. 5 | 0.666 | 3 | — | 0.0159 |
| 7 | Prompts cap. 5 | 0.663 | 4 | — | 0.0156 |
| 8 | Prompts cap. 7 | 0.368 | — | 4 | 0.0156 |

![Fusión RRF](informe/graficas/rag_fusion.png)

Un fragmento que aparece en las dos listas sube, aunque otro tenga mayor similitud pero solo aparezca en una.

## 7. Cuántos fragmentos recuperar

![Acierto según k](informe/graficas/rag_acierto_k.png)

| Método | k = 1 | k = 5 | k = 8 | k = 12 |
| --- | --- | --- | --- | --- |
| Híbrida | 16/25 | 23/25 | 24/25 | 24/25 |
| Solo vectores | 16/25 | 24/25 | 24/25 | 24/25 |
| Solo BM25 | 13/25 | 21/25 | 22/25 | 23/25 |

Primer k con el que cada método alcanza su mejor resultado: Híbrida, k = 6 (24/25); Solo vectores, k = 4 (24/25); Solo BM25, k = 12 (23/25). En este conjunto la búsqueda híbrida no supera a la de solo vectores.

`/pregunta` usa k = 8; resumen y glosario, 8; quiz, 6. Las preguntas y sus capítulos esperados los preparó el equipo del proyecto; son pocas y no permiten generalizar.

## 8. Decidir si se responde

Si ningún fragmento llega a **0.40** de similitud, se responde «fuera de alcance» sin llamar a Claude.

![Similitud por pregunta y umbral](informe/graficas/relevancia.png)

El umbral no basta: algunas preguntas ajenas lo superan y las rechaza Claude, que solo puede usar los fragmentos recibidos. Después, el código comprueba que cada cita corresponda a un capítulo recuperado.
