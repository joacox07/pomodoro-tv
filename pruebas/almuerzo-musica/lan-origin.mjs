export function parseLanOrigin(value) {
  const url = new URL(value);
  const privateIPv4 = /^(10\.\d+\.|172\.(1[6-9]|2[0-9]|3[01])\.|192\.168\.)\d+\.\d+$/;
  if (url.protocol !== 'http:' || !privateIPv4.test(url.hostname) || !url.port || url.href !== url.origin + '/') {
    throw new Error('El origen local debe tener una IPv4 privada, puerto y ninguna ruta.');
  }
  return url;
}
