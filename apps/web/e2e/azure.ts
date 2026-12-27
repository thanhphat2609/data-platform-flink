// Asks Azure itself which files are in the storage. The key stays in this process: the page gets only the answer.
import { createHmac } from "node:crypto";

export const ACCOUNT = process.env.STORAGE_ACCOUNT ?? "";
const KEY = process.env.STORAGE_KEY ?? "";

export interface Blob {
  name: string;
  bytes: number;
  changed: string;
}

export async function blobs(container: string): Promise<Blob[]> {
  const query = { comp: "list", restype: "container" };
  const found: Blob[] = [];
  for (let marker = ""; ;) {
    const xml = await get(`/${container}`, marker ? { ...query, marker } : query);
    for (const [, blob] of xml.matchAll(/<Blob>(.*?)<\/Blob>/gs))
      found.push({
        name: tag(blob, "Name"),
        bytes: Number(tag(blob, "Content-Length")),
        changed: tag(blob, "Last-Modified"),
      });
    marker = tag(xml, "NextMarker");
    if (!marker) return found;
  }
}

const tag = (xml: string, name: string) => xml.match(new RegExp(`<${name}>(.*?)</${name}>`, "s"))?.[1] ?? "";

/** Signed as Azure's "Shared Key" asks for. */
async function get(path: string, query: Record<string, string>) {
  const headers = { "x-ms-date": new Date().toUTCString(), "x-ms-version": "2021-08-06" };
  const names = Object.keys(query).sort();
  const signed = [
    `GET${"\n".repeat(11)}`,
    ...Object.entries(headers).map(([name, value]) => `${name}:${value}`),
    `/${ACCOUNT}${path}`,
    ...names.map((name) => `${name}:${query[name]}`),
  ].join("\n");
  const signature = createHmac("sha256", Buffer.from(KEY, "base64")).update(signed).digest("base64");
  const url = `https://${ACCOUNT}.blob.core.windows.net${path}?${new URLSearchParams(query)}`;
  const answer = await fetch(url, { headers: { ...headers, Authorization: `SharedKey ${ACCOUNT}:${signature}` } });
  if (!answer.ok) throw new Error(`Azure says ${answer.status}: ${(await answer.text()).slice(0, 300)}`);
  return answer.text();
}
