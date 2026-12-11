import axios from 'axios'

/**
 * Centralized API client for the ResumeIQ AI microservice.
 *
 * SECURITY NOTE:
 * VITE_* variables are bundled into browser JavaScript at build time and are NOT secret.
 * Use VITE_AI_SERVICE_API_KEY strictly for local development when talking directly
 * to the FastAPI AI service. In production, requests must flow through the Java Spring
 * Boot backend, which holds service-to-service credentials securely on the server side.
 */
export const API_BASE_URL: string =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.trim() ||
  'http://127.0.0.1:8000'

const DEV_API_KEY = (import.meta.env.VITE_AI_SERVICE_API_KEY as string | undefined)?.trim()

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60_000,
})

apiClient.interceptors.request.use((config) => {
  if (DEV_API_KEY) {
    config.headers.set('X-API-Key', DEV_API_KEY)
  }
  return config
})
