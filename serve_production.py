"""Run behind a loopback HTTPS proxy; never use the Flask development server publicly."""
import os
from waitress import serve
if os.environ.get('LAWCOURT_ENV')!='production':
    raise RuntimeError('운영 설정을 먼저 확인해 주세요.')
from app import app
if __name__=='__main__':
    serve(app,host='127.0.0.1',port=int(os.environ.get('PORT','8000')),threads=4,
          trusted_proxy='127.0.0.1',trusted_proxy_count=1,
          trusted_proxy_headers={'x-forwarded-for','x-forwarded-proto'},
          clear_untrusted_proxy_headers=True,max_request_body_size=16384,
          expose_tracebacks=False,log_socket_errors=False)
