import os
import logging
import re
import json
import traceback
import requests
from fastapi.responses import StreamingResponse

logger = logging.getLogger(__name__)

async def call_dify_stream(user_id: str, query: str, user_profile_description: str):
    """
    Calls Dify's streaming API and returns the response as a stream.
    It processes the entire workflow stream and yields a single event 
    with the final answer.
    """

    def stream_processor():
        try:
            dify_api_url = os.getenv("DIFY_API_URL")
            dify_api_key = os.getenv("DIFY_API_KEY")
            dify_app_type = os.getenv("DIFY_APP_TYPE") or "chat"

            logger.info(f"[Dify Call] Initializing stream for user '{user_id}'. Type: {dify_app_type}")

            if not dify_api_url or not dify_api_key:
                logger.error("[Dify Call] Dify API URL or Key is not configured.")
                error_payload = json.dumps({"event": "error", "message": "Dify API配置不完整", "details": "请联系管理员在后台 /config 页面中设置Dify API URL和Key。"})
                yield f"data: {error_payload}\n\n"
                return

            headers = {'Authorization': f'Bearer {dify_api_key}', 'Content-Type': 'application/json'}

            if dify_app_type == 'workflow':
                dify_endpoint = f"{dify_api_url}/workflows/run"
                payload = {"inputs": {"user_profile": user_profile_description, "query": query}, "user": user_id, "response_mode": "streaming"}
            else: # default to chat
                dify_endpoint = f"{dify_api_url}/chat-messages"
                payload = {"inputs": {}, "query": query, "user": user_id, "response_mode": "streaming"}

            logger.info(f"[Dify Call] Sending request to Dify endpoint: {dify_endpoint}")

            final_answer = None

            with requests.post(dify_endpoint, headers=headers, json=payload, stream=True, timeout=60) as r:
                logger.info(f"[Dify Call] Received response from Dify with status code: {r.status_code}")
                if r.status_code != 200:
                    error_content = r.text
                    logger.error(f"[Dify Call] Dify API returned an error: {error_content}")
                    error_payload = json.dumps({"event": "error", "message": f"Dify API返回错误 {r.status_code}", "details": error_content})
                    yield f"data: {error_payload}\n\n"
                    return

                logger.info("[Dify Call] Connection successful. Processing stream to find final answer...")
                for line in r.iter_lines():
                    if line:
                        decoded_line = line.decode('utf-8')
                        if decoded_line.startswith('data:'):
                            try:
                                data_str = decoded_line[len('data:'):].strip()
                                if data_str and data_str != '[DONE]':
                                    event_data = json.loads(data_str)
                                    
                                    # 优先从LLM节点的完成事件中获取答案，这更可靠
                                    if event_data.get('event') == 'node_finished' and final_answer is None:
                                        node_data = event_data.get('data', {})
                                        if node_data.get('node_type') == 'llm' and node_data.get('outputs', {}).get('text'):
                                            final_answer = node_data['outputs']['text']
                                            logger.info("[Dify Call] Successfully extracted final answer from LLM node_finished event.")
                                            break
                                    
                                    # 兼容旧的工作流设计，从最终事件中获取答案
                                    elif event_data.get('event') == 'workflow_finished' and final_answer is None:
                                        outputs = event_data.get('data', {}).get('outputs', {})
                                        possible_keys = ['answer', 'text', 'result', 'output']
                                        for key in possible_keys:
                                            if key in outputs and outputs[key]:
                                                final_answer = outputs[key]
                                                logger.info(f"[Dify Call] Successfully extracted final answer from workflow_finished event using key '{key}'.")
                                                break
                                        if final_answer is not None:
                                            break
                            except json.JSONDecodeError:
                                logger.warning(f"[Dify Call] Could not parse JSON from Dify event: {decoded_line}")
                                continue
            
            if final_answer is not None:
                logger.info(f"[Dify Call] Original answer from workflow: {final_answer[:150]}...")
                cleaned_answer = re.sub(r"<think>.*?</think>", "", final_answer, flags=re.DOTALL).strip()
                logger.info(f"[Dify Call] Cleaned answer to be sent: {cleaned_answer[:150]}...")
                final_payload = json.dumps({"event": "final_answer", "data": cleaned_answer})
                logger.info(f"[Dify Call] Sending final answer to client.")
                yield f"data: {final_payload}\n\n"
            else:
                logger.error("[Dify Call] Workflow finished but no 'answer' field was found in the output.")
                error_payload = json.dumps({"event": "error", "message": "未能从工作流中提取到最终答案", "details": "工作流已结束，但返回的数据中不包含 'answer' 字段。请检查Dify工作流的输出变量设置。"})
                yield f"data: {error_payload}\n\n"

        except Exception as e:
            tb_str = traceback.format_exc()
            logger.error(f"[Dify Call] An unexpected error occurred: {e}\n{tb_str}")
            error_payload = json.dumps({"event": "error", "message": "服务器内部发生意外错误", "details": str(e)})
            yield f"data: {error_payload}\n\n"

    return StreamingResponse(stream_processor(), media_type="text/event-stream")