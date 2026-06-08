# TRAZABILIDAD_MINIMA

1. localizar el fixture origen;
2. reconstruir el `ContextPlan` esperado;
3. comparar `TaskProjectionBundle` esperado vs observado;
4. revisar `ActionTrace`, `MemoryCommit` y `EpisodicEvent` por `trace_id`;
5. si hubo mutación, comprobar idempotencia y ordenamiento de secuencia.
