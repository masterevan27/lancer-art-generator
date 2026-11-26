"""Model names are matched to the server's own catalogue before a job is sent.

These workflows are authored against the Windows ComfyUI, which spells a model
held in a subfolder as 'Qwen\\Utility\\x.safetensors'. The Linux server that
renders these jobs now lists the same file as 'Qwen/Utility/x.safetensors' and
rejects the Windows name with HTTP 400 `value_not_in_list`. One expression run
is 28 jobs, so an unresolved name used to mean 28 identical rejections and no
sprites; a genuinely absent model should say so once instead.
"""
import contextlib
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from test.helpers import load_expressions


expressions = load_expressions()
art = expressions.art

REPO = Path(__file__).resolve().parent.parent
TABLE_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "expression-tables.md"

LIGHTNING = "Qwen-Image-Edit-2509-Lightning-4steps-V1.0-bf16.safetensors"
WINDOWS_LORA = "Qwen\\Utility\\" + LIGHTNING
LINUX_LORA = "Qwen/Utility/" + LIGHTNING
WINDOWS_UNET = "Qwen\\qwen_image_edit_2509_fp8_e4m3fn.safetensors"
FLAT_UNET = "qwen_image_edit_2509_fp8_e4m3fn.safetensors"


def combo(*options):
    """One plain-COMBO input definition in /object_info's own shape."""
    return [list(options)]


class Catalogue(art.Comfy):
    """A Comfy client whose /object_info answers come from a dict."""

    def __init__(self, schemas, base="http://comfy.test"):
        super().__init__(base)
        self.schemas = schemas
        self.schema_requests = []

    def _get(self, path, timeout=None):
        prefix = "/object_info/"
        assert path.startswith(prefix), path
        class_type = path[len(prefix):]
        self.schema_requests.append(class_type)
        if class_type not in self.schemas:
            raise RuntimeError("this server does not have %s" % class_type)
        return {class_type: {"input": {"required": self.schemas[class_type]}}}

    def _post(self, path, payload, timeout=30):
        raise AssertionError("a job must not be sent while a name is unresolved")


def qwen_graph(lora=WINDOWS_LORA, unet=WINDOWS_UNET):
    return {
        "2": {"class_type": "UNETLoader",
              "inputs": {"unet_name": unet, "weight_dtype": "default"}},
        "3": {"class_type": "LoraLoaderModelOnly",
              "inputs": {"model": ["2", 0], "lora_name": lora,
                         "strength_model": 1.0}},
    }


LINUX_SCHEMAS = {
    "UNETLoader": {"unet_name": combo(FLAT_UNET), "weight_dtype": combo("default")},
    "LoraLoaderModelOnly": {"lora_name": combo("SDXL/other.safetensors", LINUX_LORA)},
}


class TestModelNameResolution(unittest.TestCase):
    def test_separator_only_difference_takes_the_servers_spelling(self):
        comfy = Catalogue(LINUX_SCHEMAS)
        graph = qwen_graph()
        comfy.resolve_model_names(graph)
        self.assertEqual(graph["3"]["inputs"]["lora_name"], LINUX_LORA)
        self.assertEqual(graph["2"]["inputs"]["unet_name"], FLAT_UNET)

    def test_model_moved_to_another_folder_is_matched_by_filename(self):
        comfy = Catalogue({"LoraLoader": {
            "lora_name": combo("Video/detail_slider_krea2_loraholic.safetensors")}})
        graph = {"181": {"class_type": "LoraLoader", "inputs": {
            "lora_name": "Krea2\\Utility\\detail_slider_krea2_loraholic.safetensors"}}}
        comfy.resolve_model_names(graph)
        self.assertEqual(graph["181"]["inputs"]["lora_name"],
                         "Video/detail_slider_krea2_loraholic.safetensors")

    def test_a_name_the_server_already_lists_is_left_alone(self):
        comfy = Catalogue({"UNETLoader": {"unet_name": combo(WINDOWS_UNET)}})
        graph = {"2": {"class_type": "UNETLoader",
                       "inputs": {"unet_name": WINDOWS_UNET}}}
        comfy.resolve_model_names(graph)
        self.assertEqual(graph["2"]["inputs"]["unet_name"], WINDOWS_UNET)

    def test_values_that_are_not_model_files_are_never_rewritten(self):
        comfy = Catalogue({
            "LoadImage": {"image": combo("someone-elses-upload.png")},
            "KSampler": {"sampler_name": combo("euler", "dpmpp_2m"),
                         "scheduler": combo("simple")},
            "RMBG": {"model": combo("RMBG-1.4")},
        })
        graph = {
            "1": {"class_type": "LoadImage",
                  "inputs": {"image": "lancer-expressions/portrait.png [input]"}},
            "11": {"class_type": "KSampler",
                   "inputs": {"sampler_name": "euler", "scheduler": "simple"}},
            "13": {"class_type": "RMBG", "inputs": {"model": "RMBG-2.0"}},
        }
        before = json.dumps(graph, sort_keys=True)
        comfy.resolve_model_names(graph)
        self.assertEqual(json.dumps(graph, sort_keys=True), before)

    def test_an_absent_model_names_the_file_and_its_node(self):
        comfy = Catalogue({
            "UNETLoader": {"unet_name": combo(FLAT_UNET)},
            "LoraLoaderModelOnly": {"lora_name": combo("SDXL/sdxl_lightning_8step_lora.safetensors")},
        })
        graph = qwen_graph()
        with self.assertRaises(art.ModelCatalogError) as caught:
            comfy.resolve_model_names(graph)
        message = str(caught.exception)
        self.assertIn(LIGHTNING, message)
        self.assertIn("node 3 LoraLoaderModelOnly.lora_name", message)
        self.assertIn("comfy.test", message)
        # The resolvable sibling must not be reported as a problem.
        self.assertNotIn(FLAT_UNET, message)

    def test_an_absent_model_stops_the_job_before_it_is_sent(self):
        comfy = Catalogue({"LoraLoaderModelOnly": {"lora_name": combo()}})
        # Catalogue._post fails the test if queue() ever reaches the server.
        with self.assertRaises(art.ModelCatalogError):
            comfy.queue({"3": {"class_type": "LoraLoaderModelOnly",
                               "inputs": {"lora_name": WINDOWS_LORA}}})

    def test_two_candidates_are_reported_rather_than_guessed(self):
        comfy = Catalogue({"LoraLoaderModelOnly": {"lora_name": combo(
            "Qwen/Utility/" + LIGHTNING, "Video/" + LIGHTNING)}})
        graph = {"3": {"class_type": "LoraLoaderModelOnly",
                       "inputs": {"lora_name": "Somewhere\\Else\\" + LIGHTNING}}}
        with self.assertRaises(art.ModelCatalogError) as caught:
            comfy.resolve_model_names(graph)
        message = str(caught.exception)
        self.assertIn("Qwen/Utility/" + LIGHTNING, message)
        self.assertIn("Video/" + LIGHTNING, message)
        self.assertEqual(graph["3"]["inputs"]["lora_name"],
                         "Somewhere\\Else\\" + LIGHTNING)

    def test_a_separator_match_wins_over_an_ambiguous_filename(self):
        """This server hardlinks some models, so one file has two names.

        `hyphoria_v002.safetensors` is listed at the checkpoints root and under
        Illustrious/. Matching separators before filenames keeps that from
        being reported as two candidates.
        """
        comfy = Catalogue({"CheckpointLoaderSimple": {"ckpt_name": combo(
            "hyphoria_v002.safetensors", "Illustrious/hyphoria_v002.safetensors")}})
        graph = {"4": {"class_type": "CheckpointLoaderSimple", "inputs": {
            "ckpt_name": "Illustrious\\hyphoria_v002.safetensors"}}}
        comfy.resolve_model_names(graph)
        self.assertEqual(graph["4"]["inputs"]["ckpt_name"],
                         "Illustrious/hyphoria_v002.safetensors")

    def test_a_server_that_cannot_answer_object_info_leaves_the_graph_alone(self):
        comfy = Catalogue({})
        graph = qwen_graph()
        before = json.dumps(graph, sort_keys=True)
        comfy.resolve_model_names(graph)
        self.assertEqual(json.dumps(graph, sort_keys=True), before)

    def test_each_node_type_is_asked_for_its_schema_once(self):
        comfy = Catalogue(LINUX_SCHEMAS)
        for _ in range(3):
            comfy.resolve_model_names(qwen_graph())
        self.assertEqual(sorted(comfy.schema_requests),
                         ["LoraLoaderModelOnly", "UNETLoader"])


class LinuxComfyUI(BaseHTTPRequestHandler):
    """Enough of a forward-slash ComfyUI to run one expression job."""

    webp = b"RIFF\x24\x00\x00\x00WEBPVP8 fake sprite bytes"

    def log_message(self, *args):
        pass

    def reply(self, body, content_type="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body if isinstance(body, bytes)
                         else json.dumps(body).encode())

    def do_GET(self):
        state = self.server.state
        if self.path == "/system_stats":
            self.reply({})
        elif self.path.startswith("/object_info/"):
            class_type = self.path[len("/object_info/"):]
            schema = state["schemas"].get(class_type)
            if schema is None:
                self.send_response(404)
                self.end_headers()
                return
            self.reply({class_type: {"input": {"required": schema}}})
        elif self.path.startswith("/history/"):
            graph = state["graphs"][-1]
            save = next(node_id for node_id, node in graph.items()
                        if node["class_type"] == "SaveAnimatedWEBP")
            self.reply({"job": {"status": {"completed": True}, "outputs": {
                save: {"images": [{"filename": "sprite.webp", "subfolder": "",
                                   "type": "output"}]}}}})
        elif self.path.startswith("/view?"):
            self.reply(self.webp, "image/webp")
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        state = self.server.state
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/prompt":
            state["graphs"].append(json.loads(body)["prompt"])
            self.reply({"prompt_id": "job"})
        elif self.path == "/upload/image":
            self.reply({"name": "Hero.png", "subfolder": "lancer-expressions",
                        "type": "input"})
        else:
            self.send_response(404)
            self.end_headers()


def linux_schemas(lora_options):
    return {
        "UNETLoader": {"unet_name": combo(FLAT_UNET),
                       "weight_dtype": combo("default")},
        "LoraLoaderModelOnly": {"lora_name": combo(*lora_options)},
        "CLIPLoader": {"clip_name": combo("qwen_2.5_vl_7b_fp8_scaled.safetensors"),
                       "type": combo("qwen_image"), "device": combo("default")},
        "VAELoader": {"vae_name": combo("qwen_image_vae.safetensors")},
    }


class TestAgainstAForwardSlashServer(unittest.TestCase):
    """The real CLI and the real workflow against a Linux-style catalogue."""

    def run_cli(self, lora_options, labels="joy,anger"):
        server = ThreadingHTTPServer(("127.0.0.1", 0), LinuxComfyUI)
        server.state = {"graphs": [], "schemas": linux_schemas(lora_options)}
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        out, err = io.StringIO(), io.StringIO()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                image = Path(tmp) / "Hero.png"
                image.write_bytes(b"source portrait")
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = expressions.main([
                        "--image", str(image), "--tables", str(TABLE_FIXTURE),
                        "-e", labels, "--seed", "7", "--steps", "4",
                        "--server", "127.0.0.1:%d" % server.server_port,
                    ])
                sprites = sorted(p.name for p in
                                 (image.parent / "Hero-expressions").glob("*.webp"))
        finally:
            server.shutdown()
            worker.join(timeout=5)
        return code, out.getvalue(), err.getvalue(), server.state["graphs"], sprites

    def test_windows_names_are_resolved_and_every_sprite_is_written(self):
        code, _, err, graphs, sprites = self.run_cli([LINUX_LORA])
        self.assertEqual(code, 0, err)
        self.assertEqual(sprites, ["anger.webp", "joy.webp"])
        self.assertEqual(len(graphs), 2)
        for graph in graphs:
            lora = next(node for node in graph.values()
                        if node["class_type"] == "LoraLoaderModelOnly")
            unet = next(node for node in graph.values()
                        if node["class_type"] == "UNETLoader")
            self.assertEqual(lora["inputs"]["lora_name"], LINUX_LORA)
            self.assertEqual(unet["inputs"]["unet_name"], FLAT_UNET)

    def test_an_absent_lora_fails_once_without_sending_any_job(self):
        code, out, err, graphs, sprites = self.run_cli(
            ["SDXL/sdxl_lightning_8step_lora.safetensors"])
        self.assertEqual(code, 1)
        self.assertEqual(graphs, [])
        self.assertEqual(sprites, [])
        self.assertIn(LIGHTNING, err)
        # One report for the run, not one per expression.
        self.assertEqual(err.count(LIGHTNING), 1, err)
        self.assertEqual(err.count("cannot supply"), 1, err)
        self.assertNotIn("failed:", err)
        self.assertNotIn("rendering", out)


if __name__ == "__main__":
    unittest.main()
