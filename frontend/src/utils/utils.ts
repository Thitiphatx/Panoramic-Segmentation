export const getResourceUrl = (path?: string | null): string => {
  if (!path) {
    return ''
  }
  const resourceBaseUrl = (import.meta.env.VITE_RESOURCE_BASE_URL || '/resource').replace(/\/+$/, '')
  const trimmedPath = path.replace(/^\/+/, '')
  const encodedPath = trimmedPath.split('/').map(encodeURIComponent).join('/')

  return `${resourceBaseUrl}/${encodedPath}`
}
