from fastapi import APIRouter, HTTPException
from app.models.schemas import AnalyzeRequest, YouTubeData, HealthResponse
from app.services.youtube import fetch_youtube_data
from app.core.config import get_settings
from app.core.supabase import get_supabase
from app.core.qdrant import get_qdrant

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health():
    s = get_settings()

    # Ping Supabase
    try:
        get_supabase().table("channels").select("channel_id").limit(1).execute()
        sb_status = "ok"
    except Exception as e:
        sb_status = f"error: {e}"

    # Ping Qdrant
    try:
        get_qdrant().get_collections()
        qdrant_status = "ok"
    except Exception as e:
        qdrant_status = f"error: {e}"

    return HealthResponse(
        status="ok",
        env=s.app_env,
        supabase=sb_status,
        qdrant=qdrant_status,
    )


@router.post("/analyze/youtube", response_model=YouTubeData)
async def analyze_youtube(body: AnalyzeRequest):
    """
    Step 2 — YouTube Data API integration.
    Returns raw metadata + comments for a given Shorts URL.
    Modal processing (Steps 3–10) wired in next session.
    """
    try:
        data = await fetch_youtube_data(body.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"YouTube API error: {e}")

    return data


@router.get("/test-download")
async def test_download():
    import httpx

    video_url = "https://www.youtube.com/shorts/XLre23czIk8"
    
    apis = [
        f"https://yt-download.org/api/widget/mp4/?url={video_url}",
        f"https://loader.to/api/button/?url={video_url}&f=mp4",
        f"https://co.wuk.sh/api/json",  # cobalt API
    ]

    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
            
            # Try cobalt first -- best open API for this
            r = await client.post(
                "https://api.cobalt.tools/",
                json={"url": video_url, "videoQuality": "720"},
                headers={
                    "Accept": "application/json",
                    "Content-Type": "application/json",
                }
            )
            if r.status_code == 200:
                data = r.json()
                return {
                    "status": "ok",
                    "source": "cobalt",
                    "data": data
                }
            
            return {
                "status": "error",
                "cobalt_status": r.status_code,
                "cobalt_response": r.text[:300]
            }

    except Exception as e:
        return {"status": "error", "error": str(e)}