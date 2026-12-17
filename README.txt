SGIE - Sistema de Gestion de Inventario para E-commerce
Grupo 13 | Indexacion y Compactacion de Datos a Gran Escala
Version revisada - Fase 2

REQUISITOS
  JDK 17 o superior. No se necesitan frameworks ni dependencias externas.
  Ejecutar los comandos desde la carpeta SGIE_corregido.
  La muestra CSV incluida es de prueba; no es el dataset real de Kaggle.

1. COMPILAR Y VALIDAR
  javac -d out src/*.java tests/*.java
  java -cp out PruebasCorrecciones

  Las pruebas crean un repositorio temporal de 65 000 registros sinteticos,
  verifican las modificaciones y comparan los archivos de datos e indices
  byte por byte. Se eliminan las carpetas temporales al terminar.

2. ABRIR LA APLICACION WEB
  java -cp out ServidorWeb muestra_ecommerce.csv 2000 8080 4
  Abrir http://localhost:8080 en el navegador.
  La primera carga conserva los eventos de la muestra, sin borrado automatico.
  El servidor escucha solo en la interfaz local (127.0.0.1).
  Para detenerlo, presionar Ctrl+C.
  Para volver a abrir un repositorio existente: java -cp out ServidorWeb 8080
  Al reiniciar se compacta y reconstruyen los indices.

  Probar buscar por marca, modificar precio, eliminar e insertar. El boton
  Compactar y reindexar ejecuta mantenimiento inmediato. El mantenimiento
  automatico se activa al acumular 20 cambios. Los IDs anteriores a una
  compactacion o reinicio dejan de ser validos: buscar otra vez para obtener
  la referencia actualizada antes de modificar o eliminar.

3. DEMOSTRACION POR CONSOLA
  java -cp out Main muestra_ecommerce.csv 2000 4 10
  Argumentos: ruta CSV, maximo de filas (0 = todas), hilos, intervalo de marcado.
  Con 10 se marca una fila de cada 10 como eliminacion experimental (10%).
  Con 0 no se marca ninguna fila al cargar. Las marcas son del experimento,
  no una caracteristica de los datos originales ni una politica de la tienda.
  Main mide PACK e INDEX y verifica igualdad de los archivos; luego simula
  cuatro clientes. Si el mantenimiento ocurre mientras usan un ID anterior,
  la peticion se rechaza y se debe repetir la busqueda.

  IMPORTANTE: Main crea lsdfs_base, lsdfs_sec y lsdfs. La web usa lsdfs.
  Para probar ambos desde cero, ejecutar cada uno en una carpeta de trabajo
  distinta (copiar el proyecto sin las carpetas generadas), o respaldar y
  retirar manualmente las carpetas de una ejecucion anterior. El programa
  rechaza sobrescribir un repositorio existente. No borrar archivos propios.

4. DISEÑO QUE SE MANTIENE
  Registro.java: [estado 1 byte][longitud 4 bytes][datos variables].
  Cargador.java: CSV -> archivos por dia del mes y metadata.txt.
  Pack.java: secuencial y paralelo; particiones de registros completos.
  Index.java: secuencial y paralelo; tarea independiente por campo; seek().
  Repositorio.java: insertar, modificar, eliminar y buscar.
  ColaSincronizada.java / Peticion.java / Despachador.java: cola de peticiones.
  Mantenimiento.java: compactacion y reindexacion automatica.
  ServidorWeb.java / web/: interfaz de prueba, sin frameworks.

5. RESULTADOS Y LIMITACIONES
  - Se ejecuto en Kaggle con datos reales (2019-Nov.csv) y hasta 10 000 000 de
    registros. Los resultados estan en la carpeta evidencias_kaggle.
  - Antes de usar mas registros se debe verificar CPU, RAM y disco libres.
  - Main conserva tres copias de trabajo; revisar espacio antes de usarlo con
    varios GB. Para pruebas grandes usar PruebasNube y el notebook revisado.
  - INDEX ordena en memoria por archivo y campo. Limitar tareas si falta RAM.
    Con cuatro campos, hay como maximo cuatro tareas simultaneas, incluso si
    se indican ocho hilos. PACK admite 1, 2, 4 u 8 hilos.
  - El nombre de archivo corresponde al dia del mes, como en el diseno original;
    el experimento debe usar un solo mes. La fecha completa sigue en el registro.
  - El lector CSV admite campos entre comillas de una sola linea. Los campos
    numericos vacios se representan como cero, igual que en el codigo original.
  - La referencia versionada evita usar IDs antiguos, pero no es un mecanismo
    de autenticacion. El servidor es un prototipo local, no un servicio publico.
  - El marcado de prueba por intervalo se propone para validar PACK y debe
    quedar explicado en el informe.
  - En Kaggle, INDEX mejoro con 2 y 4 tareas en todos los tamanos (speedup de 2,02
    con 10 millones y 4 tareas). PACK paralelo fue similar o inferior al serial
    con 1, 5 y 10 millones de registros.

Dataset previsto: https://www.kaggle.com/datasets/mkechinov/ecommerce-behavior-data-from-multi-category-store
