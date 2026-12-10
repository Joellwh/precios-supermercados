# Riesgos y bloqueos

Lo que puede salir mal o frenó el proyecto, y qué se hace al respecto. Las decisiones de diseño están en el [registro de decisiones](decisiones.md).

| Riesgo o bloqueo | Impacto | Estado |
|---|---|---|
| El portal de SEPA podría bloquear a los servidores de GitHub ([lo informa otro proyecto](https://github.com/RodrigoSchmitz1/precios_sepa)) | La descarga diaria no podría correr en GitHub Actions | **Abierto.** Desde una conexión hogareña anda. El flujo [probar SEPA](../.github/workflows/probar-sepa.yml) lo comprueba. Si bloquea, la descarga corre en la PC y la transformación en la nube. |
| El portal pisa cada zip a los 7 días | Un día que no se baja se pierde, salvo que esté en el archivo comunitario | **Abierto** hasta la Fase 3. |
| El portal ignora los pedidos parciales (HTTP Range): dice aceptarlos y manda el archivo entero | Una descarga cortada no se puede retomar | **Abierto.** La Fase 3 reintenta desde cero y controla el tamaño. |
| Un día de SEPA son unos 1,6 GB en CSV y la capa gratuita guarda 10 GB | Guardar todo crudo la llena en una semana y empieza a cobrar | **Abierto.** Se decide en la Fase 1 con la medición de la Fase 2. |
