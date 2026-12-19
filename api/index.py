"""Vercel Serverless Python entrypoint exporting the Flask WSGI app."""

from app import create_app

app = create_app()
