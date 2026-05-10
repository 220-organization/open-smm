from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db import get_db
from app.models import Post, PostMetric
from app.schemas import PostRead

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("", response_model=list[PostRead])
async def list_posts(db: AsyncSession = Depends(get_db), limit: int = 100) -> list[Post]:
    q = select(Post).order_by(Post.id.desc()).limit(min(limit, 500))
    return list((await db.execute(q)).scalars().all())


@router.get("/{post_id}/metrics")
async def post_metrics(post_id: int, db: AsyncSession = Depends(get_db)) -> list[dict]:
    post = await db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    q = (
        select(PostMetric)
        .where(PostMetric.post_id == post_id)
        .order_by(PostMetric.fetched_at.desc())
        .limit(200)
    )
    rows = (await db.execute(q)).scalars().all()
    return [
        {
            "views": r.views,
            "likes": r.likes,
            "comments": r.comments,
            "shares": r.shares,
            "fetched_at": r.fetched_at.isoformat(),
        }
        for r in rows
    ]
