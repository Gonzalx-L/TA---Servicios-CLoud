import { useRef, useState } from 'react'
import { motion } from 'framer-motion'
import Header from './components/Header'
import HeroOrb from './components/HeroOrb'
import CommandPanel from './components/CommandPanel'
import ChatInterface from './components/ChatInterface'
import StatsPanel from './components/StatsPanel'
import ParticleBackground from './components/ParticleBackground'
import { MAXIMO_BYTES, aBase64, consultar, extraerCitas } from './api'
import './App.css'

function App() {
  const [activeCommand, setActiveCommand] = useState(null)
  const [messages, setMessages] = useState([])
  const [ocupado, setOcupado] = useState(false)
  const [stats, setStats] = useState({
    consultas: 0,
    fuentes: [],
    ultimaConsulta: null,
    estado: 'Sin consultas',
  })
  const siguienteId = useRef(1)
  const enCurso = useRef(false)
  // Memoria: últimos turnos respondidos con citas. Solo vive en esta pestaña.
  const historial = useRef([])
  // La grabación termina más tarde: la referencia le da el comando elegido en ese momento.
  const comandoActual = useRef(activeCommand)
  comandoActual.current = activeCommand

  const agregar = (type, content, citas = []) => {
    const id = siguienteId.current++
    setMessages((previos) => [...previos, { id, type, content, citas, timestamp: new Date() }])
    return id
  }

  const procesar = async (datos, etiqueta) => {
    if (enCurso.current) return
    enCurso.current = true
    setOcupado(true)
    const mio = agregar('user', etiqueta)
    try {
      const { mensaje, transcripcion, consulta } = await consultar({
        ...datos,
        historial: historial.current,
      })
      if (transcripcion) {
        setMessages((previos) =>
          previos.map((m) => (m.id === mio ? { ...m, content: `🎤 ${transcripcion}` } : m)),
        )
      }
      const citas = extraerCitas(mensaje)
      agregar('bot', mensaje, citas)
      // Los rechazos y el análisis de tono no llevan citas y no se recuerdan.
      if (citas.length > 0 && consulta && datos.comando !== 'tono') {
        historial.current = [
          ...historial.current,
          { pregunta: consulta, respuesta: mensaje.slice(0, 2000) },
        ].slice(-3)
      }
      const fallo = mensaje.startsWith('⚠️ Servicio no disponible')
      let estado = 'Operativo'
      if (mensaje.startsWith('ℹ️ Modo demostración')) estado = 'Demostración'
      if (fallo) estado = 'Sin servicio'
      setStats((previas) => ({
        consultas: previas.consultas + (fallo ? 0 : 1),
        fuentes: [...new Set([...citas, ...previas.fuentes])],
        ultimaConsulta: new Date(),
        estado,
      }))
    } catch (error) {
      agregar('bot', `No se pudo completar la consulta: ${error.message}`)
      setStats((previas) => ({ ...previas, estado: 'Con errores' }))
    } finally {
      enCurso.current = false
      setOcupado(false)
    }
  }

  const nuevaConversacion = () => {
    historial.current = []
    setMessages([])
  }

  const handleCommandSelect = (command) => {
    setActiveCommand(command)
    // La lista de temas no necesita texto: se pide al pulsar el botón.
    if (command === 'temas') procesar({ comando: 'temas' }, '/temas')
  }

  const handleSendMessage = (texto) => {
    const comando = activeCommand && activeCommand !== 'temas' ? activeCommand : 'pregunta'
    procesar({ comando, texto }, comando === 'pregunta' ? texto : `/${comando} ${texto}`)
  }

  const handleSendAudio = async (blob) => {
    if (!blob.size || blob.size > MAXIMO_BYTES) {
      agregar('bot', 'El audio está vacío o supera los 10 MB.')
      return
    }
    const elegido = comandoActual.current
    const comando = elegido && elegido !== 'temas' ? elegido : 'pregunta'
    try {
      await procesar({ comando, audio_base64: await aBase64(blob) }, '🎤 Audio enviado')
    } catch (error) {
      agregar('bot', error.message)
    }
  }

  return (
    <div className="app">
      <ParticleBackground />

      <Header />

      <main className="main-container">
        <HeroOrb />

        <div className="content-grid">
          <motion.div
            className="left-panel"
            initial={{ opacity: 0, x: -50 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
          >
            <CommandPanel
              activeCommand={activeCommand}
              onCommandSelect={handleCommandSelect}
              ocupado={ocupado}
            />
          </motion.div>

          <motion.div
            className="center-panel"
            initial={{ opacity: 0, y: 50 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.3 }}
          >
            <ChatInterface
              messages={messages}
              onSendMessage={handleSendMessage}
              onSendAudio={handleSendAudio}
              onAviso={(texto) => agregar('bot', texto)}
              onNueva={nuevaConversacion}
              activeCommand={activeCommand}
              ocupado={ocupado}
            />
          </motion.div>

          <motion.div
            className="right-panel"
            initial={{ opacity: 0, x: 50 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ duration: 0.5, delay: 0.4 }}
          >
            <StatsPanel stats={stats} />
          </motion.div>
        </div>
      </main>
    </div>
  )
}

export default App
