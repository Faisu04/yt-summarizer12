export default function SummaryCard({data}){
    return (
    <div className="border rounded-xl p-4 shadow-sm bg-white">
    <h2 className="text-lg font-semibold">{data.title}</h2>
    <p className="mt-2 text-sm text-gray-600">Video ID: {data.video_id}</p>
    
    
    <div className="mt-4">
    <h3 className="font-medium">Summary</h3>
    <p className="mt-2 text-gray-700 whitespace-pre-line">{data.summary}</p>
    </div>
    
    
    <details className="mt-4 text-sm text-gray-500">
    <summary className="cursor-pointer">Show full transcript</summary>
    <div className="mt-2 max-h-48 overflow-auto text-gray-700 whitespace-pre-wrap">{data.transcript}</div>
    </details>
    </div>
    )
    }