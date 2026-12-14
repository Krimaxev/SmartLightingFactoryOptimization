// Изолированная база в памяти для учебного показа на macOS и Linux.
import {PGlite} from '@electric-sql/pglite'
import {PGLiteSocketServer} from '@electric-sql/pglite-socket'
import {randomBytes} from 'node:crypto'
import {spawn} from 'node:child_process'
import {fileURLToPath} from 'node:url'

const root = fileURLToPath(new URL('../../', import.meta.url))
const port = 55437
const db = await PGlite.create()
const server = new PGLiteSocketServer({db, port, host:'127.0.0.1'})
const password = randomBytes(10).toString('hex')
const env = {...process.env, PGHOST:'127.0.0.1', PGPORT:String(port), PGUSER:'postgres',
    PGDATABASE:'postgres', PGPASSWORD:'', PGSSLMODE:'disable',
    DJANGO_SECRET_KEY:randomBytes(48).toString('hex'), DJANGO_DEBUG:'0',
    DJANGO_SUPERUSER_PASSWORD:password}
let child
function manage(...args) {
    return new Promise((resolve,reject)=>{
        child=spawn(root+'.venv/bin/python',['app/manage.py',...args],{env,cwd:root,stdio:'inherit'})
        child.once('error',reject)
        child.once('exit',(code,signal)=>code===0 || signal ? resolve() : reject(Error(args[0])))
    })
}
for (const signal of ['SIGINT','SIGTERM']) process.on(signal,()=>child?.kill(signal))
try {
    await server.start()
    await manage('migrate','--noinput','--verbosity','0')
    await manage('seed_factory')
    await manage('createsuperuser','--noinput','--username','demo','--email','demo@example.invalid')
    console.log('Демо без сохранения после остановки. http://127.0.0.1:8123/planning/')
    console.log('Пользователь demo, пароль для этого запуска',password)
    await manage('runserver','127.0.0.1:8123','--noreload','--nothreading','--insecure')
} finally {
    await server.stop()
    await db.close()

}
