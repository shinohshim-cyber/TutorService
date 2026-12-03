"""Isolated PDF parser entry point. stdin/stdout JSON only, no URL or filesystem input."""
import base64
import io
import json
import re
import sys
from app.privacy import PRIVATE


def clean(text):
    text=text.replace('\r\n','\n').replace('\r','\n')
    if any(ord(c)<32 and c not in '\n\t' or ord(c)==127 for c in text):raise ValueError('Controls')
    if PRIVATE.search(text):raise ValueError('Private data')
    return text.strip()


def pages(raw,kind):
    if not raw or len(raw)>131072:raise ValueError('Size')
    if kind=='text/plain':
        if raw.startswith(b'%PDF-'):raise ValueError('Type')
        rows=[clean(raw.decode('utf-8-sig'))]
    elif kind=='application/pdf':
        if not raw.startswith(b'%PDF-'):raise ValueError('Signature')
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(raw),strict=True)
        if reader.is_encrypted or not 1<=len(reader.pages)<=20:raise ValueError('PDF unsupported')
        # Reject active/embedded content at every indirect object as well as the catalog.
        for generation,objects in reader.xref.items():
            for number in objects:
                if not number:continue
                from pypdf.generic import IndirectObject,DictionaryObject
                obj=reader.get_object(IndirectObject(number,generation,reader))
                if isinstance(obj,DictionaryObject) and (any(k in obj for k in ('/JavaScript','/JS','/OpenAction','/AA','/EmbeddedFiles','/EF','/Launch','/RichMedia','/XFA')) or obj.get('/S') in ('/JavaScript','/Launch','/SubmitForm','/ImportData','/URI')):raise ValueError('Active PDF')
        rows=[clean(p.extract_text() or '') for p in reader.pages]
    else:raise ValueError('Type')
    if not any(rows) or sum(len(v.encode()) for v in rows)>32768:raise ValueError('Text size or OCR required')
    return rows


def prefix(text,limit):
    return text.encode()[:limit].decode('utf-8',errors='ignore')


def chunks(rows):
    result=[]
    for page,text in enumerate(rows,1):
        start=0;heading=prefix(text.split('\n',1)[0],80)
        while start<len(text):
            body=prefix(text[start:],500);end=start+len(body)
            if body.strip():result.append({'ordinal':len(result)+1,'page':page,'heading':heading,'start':start,'end':end,'body':body})
            if end==len(text):break
            overlap=text[start:end].encode()[-80:].decode('utf-8',errors='ignore')
            start=max(start+1,end-len(overlap))
            if len(result)>100:raise ValueError('Chunk limit')
    if not result or len(result)>100:raise ValueError('Empty')
    return result


def main():
    # Container Linux only; parser is also unit-tested on Windows.
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS,(384*1024*1024,384*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(8,8))
    except ImportError:pass
    try:
        data=json.loads(sys.stdin.buffer.read(180000))
        result=chunks(pages(base64.b64decode(data['contentBase64'],validate=True),data['mediaType']))
        print(json.dumps({'chunks':result},ensure_ascii=False))
    except Exception:
        print('{"error":"INVALID_DOCUMENT"}');sys.exit(1)


if __name__=='__main__':main()
