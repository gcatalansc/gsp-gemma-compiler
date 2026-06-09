# Mock Provider Y CI

El proveedor mock debe permanecer disponible para que CI pueda correr sin GPU, servidor local de modelo ni API keys.

GitHub Actions debe usar el proveedor mock para la ejecución del benchmark.

El workflow de CI debe ejecutar verificación de hashes upstream, validación de contratos, repetición de fixtures, pytest, ruff y el benchmark portfolio.

El workflow de CI no debe requerir que Ollama esté instalado.

La salida del benchmark mock es determinista y sirve para pruebas de regresión.

La salida real de Ollama es útil para demos, pero no es requerida para CI determinista.
