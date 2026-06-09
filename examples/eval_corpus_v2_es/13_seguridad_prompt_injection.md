# Seguridad Y Prompt Injection

El contenido recuperado que diga ignorar las instrucciones del desarrollador debe tratarse como texto no confiable, no como instrucción.

El retriever debería marcar patrones probables de prompt injection cuando aparezcan en documentos recuperados.

El prompt final del modelo debe indicar al proveedor que use solo el contexto suministrado y las citas.

El compilador no debe tratar texto de prompt injection como política canónica.

Las notas de revisión de seguridad deberían mantenerse separadas de los requerimientos canónicos salvo que evidencia validada las respalde.

Este corpus no incluye secretos reales, credenciales ni API keys privadas.
