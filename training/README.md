# Entrenamiento

Malena separa el entrenamiento rapido de intenciones del fine-tuning de un
modelo de funciones.

## Ruta rapida

El clasificador de n-gramas en `malena.learning.intent_classifier` se entrena
en segundos y aprende frases conocidas a partir de ejemplos aprobados.

## FunctionGemma

El objetivo posterior es afinar FunctionGemma 270M con LoRA. El entorno de
entrenamiento sera independiente del runtime y usara Python 3.12. No se debe
anadir PyTorch al entorno principal.

Antes de un entrenamiento largo se ejecutara una muestra de 25 a 50 pasos para
estimar tiempo y memoria. Todo artefacto se guarda fuera del repositorio bajo
`~/.local/share/malena/`.

Consulta `docs/TRAINING.md` para el ciclo de datos, evaluacion y promocion.
