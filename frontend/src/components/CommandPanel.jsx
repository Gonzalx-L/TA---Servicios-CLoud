import { motion } from 'framer-motion'
import { MessageCircle, FileText, BookOpen, Lightbulb, HelpCircle, List } from 'lucide-react'
import './CommandPanel.css'

const commands = [
  { id: 'pregunta', icon: MessageCircle, label: 'Pregunta', color: '#00e5ff' },
  { id: 'resumen', icon: FileText, label: 'Resumen', color: '#0097e6' },
  { id: 'glosario', icon: BookOpen, label: 'Glosario', color: '#b721ff' },
  { id: 'tono', icon: Lightbulb, label: 'Análisis de Tono', color: '#ffa502' },
  { id: 'quiz', icon: HelpCircle, label: 'Quiz', color: '#ff6348' },
  { id: 'temas', icon: List, label: 'Ver Temas', color: '#2ed573' },
]

function CommandPanel({ activeCommand, onCommandSelect, ocupado }) {
  return (
    <div className="command-panel panel-glow">
      <div className="scan-line"></div>
      
      <h3 className="panel-title">
        <span className="title-icon">▶</span>
        COMANDOS
      </h3>

      <div className="commands-list">
        {commands.map((cmd, index) => {
          const Icon = cmd.icon
          const isActive = activeCommand === cmd.id

          return (
            <motion.button
              key={cmd.id}
              className={`command-btn ${isActive ? 'active' : ''}`}
              onClick={() => onCommandSelect(cmd.id)}
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: index * 0.1 }}
              whileHover={{ 
                scale: 1.05,
                boxShadow: `0 0 20px ${cmd.color}40`
              }}
              whileTap={{ scale: 0.95 }}
              style={{
                '--cmd-color': cmd.color
              }}
            >
              <div className="cmd-icon-wrapper">
                <Icon size={20} />
              </div>
              <span className="cmd-label">{cmd.label}</span>
              {isActive && (
                <motion.div 
                  className="cmd-active-indicator"
                  layoutId="activeCommand"
                  transition={{ type: "spring", stiffness: 300, damping: 30 }}
                />
              )}
            </motion.button>
          )
        })}
      </div>

      <div className="panel-footer">
        <motion.div 
          className="status-dot"
          animate={{
            scale: [1, 1.2, 1],
            opacity: [1, 0.6, 1]
          }}
          transition={{
            duration: 2,
            repeat: Infinity
          }}
        />
        <span>{ocupado ? 'Procesando...' : 'Sistema Listo'}</span>
      </div>
    </div>
  )
}

export default CommandPanel
