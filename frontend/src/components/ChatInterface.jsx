import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Send, Loader, User, Bot, Mic, Square, Paperclip } from 'lucide-react'
import { useGrabadora } from '../useGrabadora'
import './ChatInterface.css'

const AYUDAS = {
  pregunta: 'Escribe tu pregunta sobre los libros...',
  resumen: 'Tema a resumir...',
  glosario: 'Tema del glosario...',
  tono: 'Texto cuyo tono quieres analizar...',
  quiz: 'Tema del quiz...',
}

function ChatInterface({
  messages,
  onSendMessage,
  onSendAudio,
  onAviso,
  onNueva,
  activeCommand,
  ocupado,
}) {
  const [inputValue, setInputValue] = useState('')
  const messagesEndRef = useRef(null)
  const { grabando, alternar } = useGrabadora(onSendAudio, () =>
    onAviso('No pude usar el micrófono. Revisa el permiso del navegador.'),
  )
  const bloqueado = ocupado || grabando

  useEffect(() => {
    // Al abrir la página no hay mensajes y no debe desplazarse.
    if (messages.length === 0) return
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [messages])

  const handleSubmit = (e) => {
    e.preventDefault()
    const texto = inputValue.trim()
    if (!texto || bloqueado) return
    setInputValue('')
    onSendMessage(texto)
  }

  return (
    <div className="chat-interface panel-glow">
      <div className="scan-line"></div>

      <div className="chat-header">
        <h3 className="panel-title">
          <span className="title-icon">◉</span>
          INTERFAZ DE CONSULTA
        </h3>
        {messages.length > 0 && (
          <button type="button" className="nueva-btn" onClick={onNueva} disabled={bloqueado}>
            Nueva conversación
          </button>
        )}
        {activeCommand && (
          <motion.span
            className="active-mode"
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
          >
            Modo: {activeCommand}
          </motion.span>
        )}
      </div>

      <div className="messages-container" aria-live="polite">
        <AnimatePresence>
          {messages.length === 0 ? (
            <motion.div
              className="empty-state"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
            >
              <Bot size={48} className="empty-icon" />
              <p>Esperando tu primera consulta...</p>
              <p className="empty-hint">Selecciona un comando, escribe o graba tu consulta</p>
            </motion.div>
          ) : (
            messages.map((msg) => (
              <motion.div
                key={msg.id}
                className={`message ${msg.type}`}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <div className="message-icon">
                  {msg.type === 'user' ? <User size={20} /> : <Bot size={20} />}
                </div>
                <div className="message-content">
                  {/* React muestra las respuestas como texto, nunca como HTML. */}
                  <div className="message-text">{msg.content}</div>
                  {msg.citas.length > 0 && (
                    <div className="message-sources">
                      {msg.citas.map((cita) => (
                        <span key={cita} className="source-tag">
                          📚 {cita}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="message-time">
                    {msg.timestamp.toLocaleTimeString('es-ES', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </div>
                </div>
              </motion.div>
            ))
          )}
        </AnimatePresence>

        {ocupado && (
          <motion.div
            className="message bot processing"
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
          >
            <div className="message-icon">
              <Bot size={20} />
            </div>
            <div className="message-content">
              <div className="processing-indicator">
                <Loader className="spin-icon" size={16} />
                <span>Procesando consulta...</span>
              </div>
            </div>
          </motion.div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <form className="input-form" onSubmit={handleSubmit}>
        <div className="input-wrapper">
          <input
            type="text"
            value={inputValue}
            maxLength={4096}
            onChange={(e) => setInputValue(e.target.value)}
            placeholder={
              grabando
                ? 'Grabando... pulsa detener para enviar'
                : (AYUDAS[activeCommand] ?? AYUDAS.pregunta)
            }
            aria-label="Consulta, tema o texto"
            disabled={bloqueado}
            className="message-input"
          />
          <button
            type="button"
            className={`audio-btn ${grabando ? 'grabando' : ''}`}
            onClick={alternar}
            disabled={ocupado}
            aria-label={grabando ? 'Detener grabación' : 'Grabar audio'}
            title={grabando ? 'Detener grabación' : 'Grabar audio'}
          >
            {grabando ? <Square size={20} /> : <Mic size={20} />}
          </button>
          <label className={`audio-btn ${bloqueado ? 'bloqueado' : ''}`} title="Subir audio">
            <Paperclip size={20} />
            <input
              type="file"
              accept="audio/*"
              aria-label="Subir audio"
              disabled={bloqueado}
              onChange={(e) => {
                const archivo = e.target.files[0]
                e.target.value = ''
                if (archivo) onSendAudio(archivo)
              }}
            />
          </label>
          <motion.button
            type="submit"
            className="send-btn"
            aria-label="Enviar"
            disabled={!inputValue.trim() || bloqueado}
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            <Send size={20} />
          </motion.button>
        </div>
      </form>
    </div>
  )
}

export default ChatInterface
