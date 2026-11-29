import { motion } from 'framer-motion'
import { Activity, TrendingUp, Clock, BookMarked } from 'lucide-react'
import './StatsPanel.css'

function StatsPanel({ stats }) {
  return (
    <div className="stats-panel panel-glow">
      <div className="scan-line"></div>
      
      <h3 className="panel-title">
        <span className="title-icon">◈</span>
        ESTADÍSTICAS
      </h3>

      {/* Uso de consultas */}
      <div className="stat-card">
        <div className="stat-header">
          <Activity size={20} className="stat-icon" />
          <span className="stat-label">Consultas en esta sesión</span>
        </div>
        <div className="stat-value">{stats.consultas}</div>
      </div>

      {/* Última consulta */}
      <div className="stat-card">
        <div className="stat-header">
          <Clock size={20} className="stat-icon" />
          <span className="stat-label">Última Consulta</span>
        </div>
        <div className="stat-value small">
          {stats.ultimaConsulta 
            ? new Date(stats.ultimaConsulta).toLocaleTimeString('es-ES')
            : 'Sin consultas aún'
          }
        </div>
      </div>

      {/* Fuentes citadas en las respuestas */}
      <div className="stat-card">
        <div className="stat-header">
          <BookMarked size={20} className="stat-icon" />
          <span className="stat-label">Fuentes citadas</span>
        </div>
        <div className="stat-value">{stats.fuentes.length}</div>
        {stats.fuentes.length > 0 && (
          <div className="topics-list">
            {stats.fuentes.slice(0, 3).map((fuente) => (
              <motion.div
                key={fuente}
                className="topic-tag"
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
              >
                {fuente}
              </motion.div>
            ))}
          </div>
        )}
      </div>

      {/* Indicador de rendimiento */}
      <div className="performance-indicator">
        <motion.div 
          className="perf-icon"
          animate={{
            rotate: 360,
            scale: [1, 1.1, 1]
          }}
          transition={{
            rotate: {
              duration: 10,
              repeat: Infinity,
              ease: "linear"
            },
            scale: {
              duration: 2,
              repeat: Infinity,
              ease: "easeInOut"
            }
          }}
        >
          <TrendingUp size={24} />
        </motion.div>
        <div className="perf-text">
          <div className="perf-label">Estado del Sistema</div>
          <div className="perf-status">{stats.estado}</div>
        </div>
      </div>

      {/* Consejos */}
      <motion.div 
        className="tips-card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.5 }}
      >
        <div className="tip-title">💡 Consejo</div>
        <div className="tip-content">
          Elige Resumen o Glosario para obtener respuestas más estructuradas
        </div>
      </motion.div>
    </div>
  )
}

export default StatsPanel
