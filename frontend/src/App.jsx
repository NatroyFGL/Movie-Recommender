import { Route, Routes } from 'react-router-dom'

import Navbar from './components/Navbar'
import Chat from './pages/Chat'
import Describe from './pages/Describe'
import Discover from './pages/Discover'
import ForYou from './pages/ForYou'
import Login from './pages/Login'

export default function App() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Routes>
          <Route path="/" element={<Discover />} />
          <Route path="/describe" element={<Describe />} />
          <Route path="/for-you" element={<ForYou />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/login" element={<Login />} />
        </Routes>
      </main>
    </div>
  )
}
