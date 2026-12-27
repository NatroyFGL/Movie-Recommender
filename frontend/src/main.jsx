import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'

import App from './App'
import { AuthProvider } from './auth'
import './index.css'
import { RatingsProvider } from './useRatings'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <RatingsProvider>
          <App />
        </RatingsProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
