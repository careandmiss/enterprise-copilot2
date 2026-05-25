"""
LLM 引擎 - Ollama 调用封装
===========================
支持本地 Ollama 模型调用，带流式输出和超时控制
"""
import time
import json
from typing import Generator, AsyncIterator
import httpx
from src.config import settings, get_system_prompt
from src.logger import pipeline_logger


class LLMEngine:
    """
    Ollama LLM 调用封装
    ===================
    - 支持流式输出
    - 支持 JSON 模式（用于结构化摘要）
    - 超时控制
    - 引用格式注入
    """

    def __init__(
        self,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int | None = None,
    ):
        self.model = model or settings.OLLAMA_MODEL
        self.base_url = base_url or settings.OLLAMA_BASE_URL
        self.timeout = timeout or settings.OLLAMA_TIMEOUT

    def generate(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> str:
        """
        同步生成（非流式）
        ==================
        """
        start = time.time()
        system = system_prompt or get_system_prompt()

        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 2048,
            },
        }

        if json_mode:
            payload["format"] = "json"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                result = response.json()
                answer = result.get("response", "").strip()

                duration_ms = int((time.time() - start) * 1000)
                pipeline_logger.log(
                    step="generate",
                    doc_id=None,
                    input_data={"model": self.model, "prompt_len": len(prompt)},
                    output_data={"answer_len": len(answer), "duration_ms": duration_ms},
                )

                return answer

        except httpx.TimeoutException:
            pipeline_logger.error(
                "generate", None,
                f"Ollama 超时 ({self.timeout}s)，模型: {self.model}"
            )
            raise TimeoutError(f"Ollama 请求超时（{self.timeout}秒）")
        except httpx.ConnectError:
            pipeline_logger.error(
                "generate", None,
                f"无法连接 Ollama，请确认 Ollama 已启动: {self.base_url}"
            )
            raise ConnectionError(
                f"无法连接到 Ollama ({self.base_url})，"
                "请运行: ollama serve"
            )
        except Exception as e:
            pipeline_logger.error("generate", None, str(e))
            raise

    def generate_stream(
        self,
        prompt: str,
        system_prompt: str | None = None,
        temperature: float = 0.3,
    ) -> Generator[str, None, None]:
        """
        流式生成
        ========
        """
        system = system_prompt or get_system_prompt()

        payload = {
            "model": self.model,
            "prompt": prompt,
            "system": system,
            "stream": True,
            "options": {
                "temperature": temperature,
                "num_predict": 2048,
            },
        }

        start = time.time()
        tokens = 0

        try:
            with httpx.Client(timeout=self.timeout) as client:
                with client.stream(
                    "POST",
                    f"{self.base_url}/api/generate",
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    for line in response.iter_lines():
                        if line:
                            try:
                                data = json.loads(line)
                                token = data.get("response", "")
                                tokens += 1
                                yield token
                            except json.JSONDecodeError:
                                continue

        except Exception as e:
            yield f"\n[错误] {e}"

        duration_ms = int((time.time() - start) * 1000)
        pipeline_logger.log(
            step="generate_stream",
            doc_id=None,
            input_data={"model": self.model},
            output_data={"tokens": tokens, "duration_ms": duration_ms},
        )

    def generate_json(self, prompt: str, system_prompt: str | None = None) -> dict:
        """
        生成 JSON 格式输出
        ==================
        用于结构化摘要场景
        """
        answer = self.generate(prompt, system_prompt, temperature=0.1, json_mode=True)

        # 尝试解析 JSON
        try:
            # 提取 JSON 块（可能有 markdown 包裹）
            json_str = answer
            if "```json" in answer:
                json_str = answer.split("```json")[1].split("```")[0].strip()
            elif "```" in answer:
                json_str = answer.split("```")[1].split("```")[0].strip()

            return json.loads(json_str)
        except json.JSONDecodeError:
            pipeline_logger.error(
                "generate_json", None,
                f"JSON 解析失败，原始输出: {answer[:200]}"
            )
            return {"error": "JSON 解析失败", "raw_output": answer}

    def health_check(self) -> dict:
        """检查 Ollama 连接状态"""
        try:
            with httpx.Client(timeout=5) as client:
                response = client.get(f"{self.base_url}/api/tags")
                models = response.json().get("models", [])
                model_names = [m.get("name", "") for m in models]

                # 检查当前模型是否存在
                current_available = self.model in model_names

                return {
                    "status": "ok",
                    "connected": True,
                    "available_models": model_names,
                    "current_model": self.model,
                    "current_available": current_available,
                }
        except Exception as e:
            return {
                "status": "error",
                "connected": False,
                "error": str(e),
                "hint": "请运行 'ollama serve' 启动 Ollama",
            }
