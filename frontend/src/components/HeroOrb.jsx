import { motion } from 'framer-motion'
import './HeroOrb.css'

function HeroOrb() {
  return (
    <div className="hero-orb-container">
      <motion.div 
        className="orb-wrapper"
        animate={{ 
          rotate: 360,
        }}
        transition={{ 
          duration: 40, 
          repeat: Infinity, 
          ease: "linear" 
        }}
      >
        {/* Orbe principal */}
        <motion.div 
          className="main-orb"
          animate={{
            scale: [1, 1.1, 1],
            boxShadow: [
              '0 0 60px 20px rgba(0, 229, 255, 0.4), 0 0 100px 40px rgba(183, 33, 255, 0.2)',
              '0 0 80px 30px rgba(0, 229, 255, 0.6), 0 0 120px 50px rgba(183, 33, 255, 0.3)',
              '0 0 60px 20px rgba(0, 229, 255, 0.4), 0 0 100px 40px rgba(183, 33, 255, 0.2)'
            ]
          }}
          transition={{
            duration: 3,
            repeat: Infinity,
            ease: "easeInOut"
          }}
        />

        {/* Anillos orbitales */}
        {[...Array(3)].map((_, i) => (
          <motion.div
            key={i}
            className="orbital-ring"
            style={{
              width: `${150 + i * 60}px`,
              height: `${150 + i * 60}px`,
            }}
            animate={{
              rotate: i % 2 === 0 ? 360 : -360,
              opacity: [0.3, 0.6, 0.3]
            }}
            transition={{
              rotate: {
                duration: 15 - i * 3,
                repeat: Infinity,
                ease: "linear"
              },
              opacity: {
                duration: 2 + i,
                repeat: Infinity,
                ease: "easeInOut"
              }
            }}
          />
        ))}

        {/* Partículas flotantes */}
        {[...Array(8)].map((_, i) => (
          <motion.div
            key={`particle-${i}`}
            className="floating-particle"
            style={{
              left: `${Math.cos((i * Math.PI * 2) / 8) * 100 + 50}%`,
              top: `${Math.sin((i * Math.PI * 2) / 8) * 100 + 50}%`,
            }}
            animate={{
              scale: [0, 1, 0],
              opacity: [0, 1, 0],
            }}
            transition={{
              duration: 3,
              repeat: Infinity,
              delay: i * 0.3,
              ease: "easeInOut"
            }}
          />
        ))}
      </motion.div>

      {/* Texto central */}
      <motion.div 
        className="orb-text"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1, duration: 1 }}
      >
        <motion.h2
          animate={{
            textShadow: [
              '0 0 10px rgba(0, 229, 255, 0.5)',
              '0 0 20px rgba(0, 229, 255, 0.8)',
              '0 0 10px rgba(0, 229, 255, 0.5)'
            ]
          }}
          transition={{
            duration: 2,
            repeat: Infinity
          }}
        >
          J.A.R.V.I.S
        </motion.h2>
        <p>Just A Rather Very Intelligent System</p>
      </motion.div>
    </div>
  )
}

export default HeroOrb
