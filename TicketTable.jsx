import React, {useState} from 'react'

export default function TicketTable({tickets, refresh, onSelect, onIngest}){
  const [channel, setChannel] = useState("email")
  const [text, setText] = useState("")

  async function submitIngest(e){
    e.preventDefault()
    if(!text.trim()) return
    try{
      await onIngest(channel, text)
      setText("")
      refresh()
    }catch(e){
      alert("Ingest failed")
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-semibold">Incoming Tickets</h2>
        <div>
          <button className="px-3 py-1 bg-indigo-600 text-white rounded mr-2" onClick={refresh}>Refresh</button>
        </div>
      </div>

      <form className="mb-4 p-3 border rounded" onSubmit={submitIngest}>
        <div className="flex gap-2">
          <select className="border p-2 rounded" value={channel} onChange={e=>setChannel(e.target.value)}>
            <option value="email">email</option>
            <option value="chat">chat</option>
            <option value="twitter">twitter</option>
            <option value="voice">voice</option>
          </select>
          <input className="flex-1 border p-2 rounded" placeholder="Type a ticket message to ingest" value={text} onChange={e=>setText(e.target.value)} />
          <button type="submit" className="px-3 py-2 bg-green-600 text-white rounded">Ingest</button>
        </div>
      </form>

      <table className="w-full text-sm">
        <thead className="text-left text-gray-500">
          <tr>
            <th>ID</th><th>Channel</th><th>Priority</th><th>Intent</th><th>Sentiment</th><th>Compliance</th><th>Created</th><th></th>
          </tr>
        </thead>
        <tbody>
          {tickets.map(t=>(
            <tr key={t.id} className="border-t">
              <td className="py-2">{t.id}</td>
              <td>{t.channel}</td>
              <td><span className={`px-2 py-0.5 rounded ${t.priority==='P1' ? 'bg-red-200 text-red-800' : t.priority==='P2' ? 'bg-yellow-100 text-yellow-800' : 'bg-green-100 text-green-800'}`}>{t.priority}</span></td>
              <td>{t.intent}</td>
              <td>{t.sentiment}</td>
              <td>{t.compliance_flag ? "⚠️" : "OK"}</td>
              <td>{new Date(t.created_at).toLocaleString()}</td>
              <td><button className="text-sm text-indigo-600" onClick={()=> onSelect(t)}>View</button></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
