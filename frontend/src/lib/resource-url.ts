const resourceBaseUrl = (import.meta.env.VITE_RESOURCE_BASE_URL || '/resource').replace(/\/+$/, '')

export const getResourceUrl = (path?: string | null): string => {
  if (!path) {
    return ''
  }

  const normalizedPath = path.replace(/^\/+/, '').replace(/^resource\//, '')
  const baseWithResourcePath = resourceBaseUrl.endsWith('/resource')
    ? resourceBaseUrl
    : `${resourceBaseUrl}/resource`
  const encodedPath = normalizedPath.split('/').map(encodeURIComponent).join('/')

  return `${baseWithResourcePath}/${encodedPath}`
}
