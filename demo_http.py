"""Cliente HTTP de prueba; el LSDFS y el mantenimiento se ejecutan en Java."""
import json
import shutil
import socket
import subprocess
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler
from urllib.error import HTTPError


def probar_servidor(csv, compilados, carpeta_web, carpeta_resultados, filas=100_000, hilos=4):
    carpeta_resultados = Path(carpeta_resultados).resolve()
    trabajo = carpeta_resultados / ('demo_' + uuid.uuid4().hex[:8])
    trabajo.mkdir()
    shutil.copytree(carpeta_web, trabajo / 'web')
    registro = carpeta_resultados / 'demo_http.json'
    bitacora = carpeta_resultados / 'demo_servidor.txt'
    with socket.socket() as conexion:
        conexion.bind(('127.0.0.1', 0))
        puerto = conexion.getsockname()[1]
    url = f'http://127.0.0.1:{puerto}'
    evidencias = []
    def solicitar(operacion, parametros=None, escritura=False, codigo_esperado=200):
        parametros = parametros or {}
        cuerpo = urlencode(parametros).encode() if escritura else None
        destino = url + '/api/' + operacion
        if not escritura and parametros:
            destino += '?' + urlencode(parametros)
        # sin proxy ni servicios externos: cliente y servidor en el mismo entorno de ejecucion
        cliente = build_opener(ProxyHandler({}))
        try:
            with cliente.open(destino, data=cuerpo, timeout=180) as respuesta:
                codigo = respuesta.status
                datos = json.load(respuesta)
        except HTTPError as error:
            codigo = error.code
            datos = json.load(error)
        if codigo != codigo_esperado or bool(datos.get('ok')) != (codigo_esperado == 200):
            raise AssertionError((operacion, codigo, datos))
        return datos
    def guardar(paso, datos):
        evidencias.append({'paso': paso, 'resultado': datos})
        print(paso, ':', json.dumps(datos, ensure_ascii=False)[:350], flush=True)
    def buscar(marca):
        return solicitar('buscar', {'campo':'brand', 'min':marca, 'max':marca, 'limite':100})
    proceso = None
    correcto = False
    with bitacora.open('w', encoding='utf-8') as salida:
        try:
            proceso = subprocess.Popen(['java','-cp',str(Path(compilados).resolve()),'ServidorWeb',str(Path(csv).resolve()),str(filas),str(puerto),str(hilos)],cwd=trabajo,stdout=salida,stderr=subprocess.STDOUT)
            vencimiento = time.monotonic()+180
            while True:
                if proceso.poll() is not None: raise RuntimeError('Servidor termino; revisar demo_servidor.txt')
                if time.monotonic()>vencimiento: raise TimeoutError('Servidor no inicio dentro del limite')
                try:
                    estado = solicitar('estado'); break
                except OSError: time.sleep(0.5)
            assert not estado['indiceDesactualizado'] and estado['cambiosPendientes']==0
            guardar('1. Indice inicial actualizado', estado)
            with build_opener(ProxyHandler({})).open(url+'/',timeout=10) as respuesta:
                assert respuesta.status==200 and b'<html' in respuesta.read().lower()
            guardar('2. Pagina web servida por Java', {'http':200})
            marca = 'sgie_demo_'+uuid.uuid4().hex[:10]
            def insertar(numero):
                return solicitar('insertar', {'fecha':'2019-11-01 00:00:00','tipo':'purchase','product_id':str(8000000000000000000+numero),'categoria':'prueba.sgie','marca':marca,'precio':'123.45'}, True)
            nuevo = insertar(0)
            guardar('3. Insercion desde cliente HTTP', nuevo)
            estado = solicitar('estado')
            assert estado['indiceDesactualizado'] and estado['cambiosPendientes']==1
            guardar('4. Indice desactualizado tras insertar', estado)
            datos = buscar(marca)
            assert len(datos['resultados'])==1 and datos['lecturasSecuenciales']>0
            guardar('5. Busqueda encuentra registro aun sin reindexar', datos)
            cambio = solicitar('modificar', {'id':datos['resultados'][0]['id'],'precio':'456.78'}, True)
            datos = buscar(marca)
            assert len(datos['resultados'])==1 and datos['resultados'][0]['precio']=='456.78'
            guardar('6. Modificacion reflejada en consulta', datos)
            borrado = solicitar('eliminar', {'id':datos['resultados'][0]['id']}, True)
            assert not buscar(marca)['resultados']
            guardar('7. Eliminacion logica reflejada en consulta', borrado)
            assert solicitar('estado')['cambiosPendientes']==3
            # 17 peticiones de escritura, enviadas por cuatro clientes simultaneos
            with ThreadPoolExecutor(max_workers=4) as clientes:
                agregados = list(clientes.map(insertar, range(1,18)))
            assert len({dato['id'] for dato in agregados})==17
            guardar('8. Peticiones concurrentes por cola', {'clientes':4,'inserciones':17})
            vencimiento = time.monotonic()+180
            while True:
                estado=solicitar('estado')
                if not estado['indiceDesactualizado'] and estado['cambiosPendientes']==0: break
                if time.monotonic()>vencimiento: raise TimeoutError('Mantenimiento automatico no termino')
                time.sleep(0.5)
            guardar('9. Mantenimiento automatico sin pulsar el boton', estado)
            datos=buscar(marca)
            assert len(datos['resultados'])==17 and datos['lecturasSecuenciales']==0
            guardar('10. Busqueda posterior usa indices reconstruidos', {'cantidad':len(datos['resultados']),'lecturasIndice':datos['lecturasIndice'],'lecturasSecuenciales':datos['lecturasSecuenciales']})
            antiguo=solicitar('eliminar',{'id':agregados[0]['id']},True,codigo_esperado=400)
            guardar('11. Referencia anterior rechazada tras compactar', antiguo)
            salida.flush()
            texto=bitacora.read_text(encoding="utf-8")
            assert "[mantenimiento]" in texto and "2 registros borrados fisicamente" in texto, texto
            correcto=True
        finally:
            if proceso is not None:
                proceso.terminate()
                try: proceso.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proceso.kill(); proceso.wait()
            registro.write_text(json.dumps({'correcto':correcto,'csv':str(csv),'filas_solicitadas':filas,'hilos':hilos,'pruebas':evidencias},ensure_ascii=False,indent=2),encoding='utf-8')
    # solo retirar el repositorio temporal generado para esta prueba, nunca el dataset original
    shutil.rmtree(trabajo)
    return registro

if __name__=='__main__':
    import sys
    probar_servidor(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4],int(sys.argv[5]))
