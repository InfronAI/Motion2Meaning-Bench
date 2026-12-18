"""Harbor adapter for frozen dev-supervised classifiers, without an API or tools on the host."""

import json

from harbor.agents.base import BaseAgent

from .supervised import AGENT, ALGORITHM, MODELS, STORE


class MotionRidge(BaseAgent):
    @staticmethod
    def name():
        return AGENT

    def version(self):
        return "0.3.0"

    async def setup(self, environment):
        if self.model_name not in MODELS:
            raise ValueError("Use a motion classifier trained with experiments/ridge.py")
        await environment.upload_file(source_path=ALGORITHM, target_path="/app/motion.py")
        await environment.upload_file(
            source_path=STORE / (self.model_name + ".json"), target_path="/app/weights.json"
        )

    async def run(self, instruction, environment, context):
        result = await environment.exec(
            command="python3 -I /app/motion.py /app/input.mp4 /app/weights.json /app/output/answer.json",
            timeout_sec=45,
        )
        if result.return_code:
            raise RuntimeError(f"Motion classification failed: {result.stderr}")
        context.metadata = json.loads(result.stdout)
