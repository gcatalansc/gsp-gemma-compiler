> [!WARNING]
> **DOCUMENTO HISTÓRICO.** Conservado para trazabilidad. No describe el estado vigente; consulte `docs/README.md` y `docs/GSP_TECHNICAL_SPECIFICATION_V0_2.md`.

# Human Review One-Click Launcher

## Objetivo

Permitir revisar el paquete humano A/B sin comandos manuales.

Desde Windows Explorer, ejecutar:

```powershell
LAUNCH_HUMAN_REVIEW.cmd
```

El launcher:

1. Usa `reports-human-eval-release-v1` por defecto.
2. Si falta `human_eval_pack.json`, lo genera desde el benchmark canonico
   `reports-release-run-v1`.
3. Construye el Trace Explorer y copia solo sus archivos publicos a `review-public/`.
4. Construye `review-public/human_review.html`.
5. Busca un puerto libre desde `7860`.
6. Abre el navegador en la pantalla de revision humana.

La clave que revela si A/B es RAG o compiled se escribe en
`private/human_eval_answer_key.json`. El servidor expone exclusivamente
`review-public/`, por lo que la evaluacion permanece realmente ciega.
7. Mantiene un servidor local activo hasta cerrar la terminal.

## Como revisar

En `human_review.html`:

- leer la consulta;
- revisar la evidencia disponible;
- comparar Respuesta A vs Respuesta B sin ver el modo;
- elegir `Gana A`, `Gana B` o `Empate`;
- puntuar la rubrica;
- agregar notas;
- exportar `human_review_results.json`.

La revision queda en `localStorage` del navegador hasta exportarla o limpiarla.

## Comandos equivalentes

Construir sin levantar servidor:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch_human_review.ps1 -BuildOnly
```

Levantar sin abrir navegador:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch_human_review.ps1 -NoBrowser
```

Usar explicitamente otro paquete historico:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\launch_human_review.ps1 -ReportDir reports-human-eval-e4b-v4 -SourceReport reports-development-e4b-v4
```

## Nota metodologica

El archivo `human_eval_answer_key.json` existe para analisis posterior, pero no
debe usarse durante la revision. La pantalla de revision no muestra cual
respuesta viene de RAG o de `compiled`.
