import React, {useState, useEffect, useRef} from 'react'
import axios from 'axios'

export default function TicketModal({ticket, onClose}){
  const [loading, setLoading] = useState(false)
  const [messages, setMessages] = useState([]) // {role, text, options?}
  const [input, setInput] = useState("")
  const [sessionId, setSessionId] = useState(null)
  const chatRef = useRef(null)

  useEffect(()=> {
    let initMsgs = [{role:'user', text: ticket.raw_text}]
    // if backend returned AI reply at ingest, show it
    if(ticket.ai_reply){
      initMsgs.push({role:'assistant', text: ticket.ai_reply, options: ticket.options || []})
    }
    setMessages(initMsgs)
  }, [ticket])

  useEffect(()=> {
    if(chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

  async function converseSend(text){
    if(!text || !text.trim()) return
    setMessages(m=>[...m, {role:'user', text}])
    setInput("")
    setLoading(true)
    try{
      const res = await axios.post('http://localhost:8000/converse', { 
        ticket_id: ticket.id, 
        message: text, 
        session_id: sessionId 
      })
      const data = res.data
      setSessionId(data.session_id)
      // append assistant reply with options
      setMessages(m=>[...m, {role:'assistant', text: data.reply, options: data.options || []}])
    }catch(e){
      alert("Converse failed")
    }finally{
      setLoading(false)
    }
  }

  async function handleOptionSelect(opt){
    await converseSend(opt)
  }

  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
      <div className="bg-white w-11/12 md:w-3/4 lg:w-2/3 p-4 rounded shadow-lg">
        <div className="flex justify-between items-start">
          <h3 className="text-lg font-semibold">Ticket #{ticket.id} — {ticket.intent}</h3>
          <button className="px-2 py-1 text-sm" onClick={onClose}>Close</button>
        </div>

        <div className="mt-3">
          <div ref={chatRef} className="h-96 overflow-auto border rounded p-3 bg-gray-50">
            {messages.map((m,i)=> (
              <div key={i} className={`mb-3 ${m.role==='user' ? 'text-right' : 'text-left'}`}>
                <div className={`inline-block p-2 rounded ${m.role==='user' ? 'bg-blue-500 text-white' : 'bg-gray-200 text-gray-800'}`}>
                  {m.text}
                </div>
                {m.role==='assistant' && m.options && m.options.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {m.options.map((opt, idx)=> (
                      <button 
                        key={idx} 
                        className="px-3 py-1 bg-indigo-600 text-white text-sm rounded hover:bg-indigo-700"
                        onClick={()=>handleOptionSelect(opt)}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="mt-3 flex gap-2">
            <input 
              className="flex-1 border p-2 rounded" 
              placeholder="Ask or reply..." 
              value={input} 
              onChange={e=>setInput(e.target.value)} 
              onKeyDown={e=>{ if(e.key==='Enter'){ converseSend(input) } }} 
            />
            <button 
              className="px-3 py-2 bg-blue-600 text-white rounded" 
              onClick={()=>converseSend(input)} 
              disabled={loading || !input}
            >
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
