export default function Loader(){
    return (
    <div className="flex items-center gap-3 text-sm text-gray-500">
    <svg className="animate-spin h-5 w-5" viewBox="0 0 24 24">
    <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" opacity="0.2" />
    <path d="M4 12a8 8 0 018-8" stroke="currentColor" strokeWidth="4" strokeLinecap="round"/>
    </svg>
    Processing video — this may take a minute for long videos
    </div>
    )
    }