# Riesgos y bloqueos

Lo que puede salir mal o frenó el proyecto, y qué se hace al respecto. Las decisiones de diseño están en el [registro de decisiones](decisiones.md).

| Riesgo o bloqueo | Impacto | Estado |
|---|---|---|
| El portal de SEPA podría bloquear a los servidores de GitHub ([lo informa otro proyecto](https://github.com/RodrigoSchmitz1/precios_sepa)) | La descarga diaria no podría correr en GitHub Actions | **Descartado en parte.** El 2026-12-10, el flujo [probar SEPA](../.github/workflows/probar-sepa.yml) leyó desde GitHub Actions el principio de los 7 zips. Falta una descarga completa, en la Fase 3. |
| El portal pisa cada zip a los 7 días | Un día que no se baja se pierde, salvo que esté en el archivo comunitario | **Abierto** hasta la Fase 3. |
| El portal ignora los pedidos parciales (HTTP Range): dice aceptarlos y manda el archivo entero | Una descarga cortada no se puede retomar | **Abierto.** La Fase 3 reintenta desde cero y controla el tamaño. |
| Un día de SEPA son unos 1,6 GB en CSV y el plan gratuito de MotherDuck guarda 10 GB | No entra la historia cruda en la nube | **Abierto.** Lo crudo queda en disco (D-004); qué se publica se decide en la Fase 1 con la medición de la Fase 2. |
| Las descargas desde la PC fallan seguido: el 2026-12-09, 17 intentos se cortaron porque llegaron datos dañados, con Python y con `curl` | Una ingesta sin reintentos pierde días | **Abierto.** Los 8 zips bajados están sanos (zip verificado). La Fase 3 reintenta y verifica cada archivo. El 2026-12-16 también llegó dañada la extensión de MotherDuck, que viene de otro servidor (2 de 4 descargas, una con el tamaño correcto y el contenido alterado): el problema está en la conexión de la PC, no en el portal. La ingesta diaria corre en GitHub Actions. |
| No todos los comercios informan todos los días: entre el 2 y el 9 de diciembre, La Agrícola Regional faltó 3 días y Farmacity otros 3 | Un índice que confunda "no informó" con "dejó de vender" mide una inflación falsa | **Abierto.** Se mide en la Fase 2 y se define en el método del índice (Fase 1). |
| El conector de PostgreSQL de Looker Studio trae como máximo 150.000 filas por consulta y solo lista tablas del esquema `public` ([ayuda de Google](https://support.google.com/looker-studio/answer/7288010)) | Un tablero sobre precios sin agregar quedaría truncado sin avisar | **Abierto.** El tablero lee tablas agregadas, con consultas personalizadas (Fase 7). |
| El plan gratuito de MotherDuck puede cambiar sus límites | El tablero publicado dejaría de actualizarse | **Abierto.** Todo se puede reconstruir desde los zips en disco; en la nube solo van tablas finales chicas. |
