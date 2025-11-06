import React, { useState } from 'react'
import axios from 'axios'
import SummaryCard from './components/SummaryCard'
import Loader from './components/Loader'


export default function App(){
const [url, setUrl] = useState('')
const [loading, setLoading] = useState(false)
const [summary, setSummary] = useState(null)
const [error, setError] = useState(null)


const handleSubmit = async (e) =>{
e.preventDefault()
setError(null)
setSummary(null)
if(!url) return setError('Please enter a YouTube URL')
setLoading(true)
try{
const res = await axios.post('/api/summarize', 
  { youtube_url: url, max_length: 150 },
  { 
    headers: {
      'Content-Type': 'application/json'
    }
  }
)
setSummary(res.data)
}catch(err){
console.error('API Error:', err)  // Debug log
setError(err?.response?.data?.error || err.message || 'Something went wrong')
}finally{
setLoading(false)
}
}


return (
<div className="min-h-screen bg-gray-50 flex items-center justify-center p-4">
<div className="w-full max-w-3xl bg-white shadow-lg rounded-2xl p-6">
<h1 className="text-2xl font-semibold mb-2">YouTube Video Summarizer</h1>
<p className="text-sm text-gray-500 mb-6">Paste a YouTube link and get a short, accurate summary.</p>


<form onSubmit={handleSubmit} className="flex gap-2">
<input
className="flex-1 border rounded-lg px-4 py-2 focus:outline-none focus:ring-2 focus:ring-indigo-300"
placeholder="https://www.youtube.com/watch?v=..."
value={url}
onChange={(e)=>setUrl(e.target.value)}
/>
<button className="bg-indigo-600 text-white rounded-lg px-4 py-2 hover:bg-indigo-700" disabled={loading}>
{loading ? 'Summarizing...' : 'Summarize'}
</button>
</form>


{error && <div className="mt-4 text-red-600">{error}</div>}


<div className="mt-6">
{loading && <Loader />}
{summary && <SummaryCard data={summary} />}
</div>


<footer className="mt-6 text-xs text-gray-400">Powered by Whisper + Transformers • For demos only</footer>
</div>
</div>
)
}