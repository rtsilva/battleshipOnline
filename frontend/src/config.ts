/**
 * Where the backend lives.
 * - Production build: VITE_SERVER_URL (e.g. https://battleship.onrender.com).
 * - Local dev: the same host the page was loaded from, port 8000, so a second
 *   device on your network can join via http://<your-LAN-IP>:5173.
 */
const fallback = `${window.location.protocol}//${window.location.hostname}:8000`;

export const SERVER_URL: string = (import.meta.env.VITE_SERVER_URL ?? fallback).replace(/\/+$/, '');

export const WS_URL: string = SERVER_URL.replace(/^http/, 'ws') + '/ws';
