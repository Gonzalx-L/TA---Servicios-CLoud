---
name: testing-patterns
description: Cómo escribir pruebas para ingesta, recuperación, citas, salidas JSON y acceso.
---
- Sin red ni claves: sustituir las llamadas externas por dobles.
- Archivos temporales con `tmp_path`; fecha inyectada para el límite diario.
- Por cada salida estructurada, probar un caso válido y uno rechazado.
- Las reglas de acceso se prueban contra la API con `TestClient`.
