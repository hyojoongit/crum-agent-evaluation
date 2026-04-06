"""OmniParser-based UI element detection with GPT vision selection"""

import base64
from io import BytesIO
from PIL import Image
from pathlib import Path
from openai import OpenAI
import sys
import os

# Add util to path for legacy imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from util.utils import get_som_labeled_img, check_ocr_box, get_caption_model_processor, get_yolo_model
from agent.core.json_utils import save_json
from agent.core.rate_limit import handle_rate_limit


def image_to_base64(image):
    """Convert PIL Image to base64 string."""
    buffered = BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode('utf-8')


@handle_rate_limit(max_retries=3)
def _select_element_with_gpt(task, annotated_img_base64, parsed_content, api_key, model):
    """Internal GPT call with rate limit handling."""
    client = OpenAI(api_key=api_key)
    
    elements_text = "\n".join([
        f"[{idx}]: {elem.get('content', 'No description')}"
        for idx, elem in enumerate(parsed_content)
    ])
    
    prompt = f"""Analyze this screenshot with numbered UI elements.

**Task:** {task}
**Detected Elements:**
{elements_text}

Select the element that matches the task. Respond with JSON only:
{{"element_id": <number>, "confidence": "high|medium|low", "reasoning": "..."}}"""
    
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a UI automation assistant. Respond with valid JSON only."},
            {"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{annotated_img_base64}"}}
            ]}
        ],
        max_tokens=300,
        temperature=0.1
    )
    
    return response.choices[0].message.content.strip()


def select_element(task, annotated_img_base64, parsed_content, api_key, model="gpt-4o-mini"):
    """Select element from parsed content using GPT vision."""
    import json
    
    try:
        result_text = _select_element_with_gpt(task, annotated_img_base64, parsed_content, api_key, model)
        
        # Clean markdown
        for marker in ["```json", "```"]:
            result_text = result_text.replace(marker, "")
        result_text = result_text.strip()
        
        result = json.loads(result_text)
        element_id = result.get("element_id")
        
        if element_id is None or element_id < 0 or element_id >= len(parsed_content):
            raise ValueError(f"Invalid element_id: {element_id}")
        
        return result
        
    except Exception as e:
        return {
            "element_id": None,
            "confidence": "low",
            "reasoning": f"Error: {str(e)}",
            "error": str(e)
        }


def analyze_with_omniparser(task, image, api_key, config, results_dir=None):
    """
    Analyze image with OmniParser + GPT vision.
    
    Returns dict with x, y, confidence, reasoning, element, annotated_image
    """
    if results_dir is None:
        results_dir = Path("poc_results/omniparser")
    else:
        results_dir = Path(results_dir)
    
    results_dir.mkdir(parents=True, exist_ok=True)
    
    # Save original
    image.save(results_dir / "original.png")
    
    # Load models
    som_model = get_yolo_model(model_path=config.omniparser.model_path)
    caption_model_processor = get_caption_model_processor(
        model_name="florence2",
        model_name_or_path=config.omniparser.caption_model_path
    )
    
    # OCR detection
    (text, ocr_bbox), _ = check_ocr_box(
        image,
        display_img=False,
        output_bb_format='xyxy',
        easyocr_args={'text_threshold': config.ocr.text_threshold}
    )
    
    # OmniParser detection
    box_overlay_ratio = max(image.size) / 3200
    draw_bbox_config = {
        'text_scale': 0.8 * box_overlay_ratio,
        'text_thickness': max(int(2 * box_overlay_ratio), 1),
        'text_padding': max(int(3 * box_overlay_ratio), 1),
        'thickness': max(int(3 * box_overlay_ratio), 1),
    }
    
    annotated_img_base64, label_coordinates, parsed_content_list = get_som_labeled_img(
        image,
        som_model,
        BOX_TRESHOLD=config.omniparser.box_threshold,
        output_coord_in_ratio=config.vision.output_coord_in_ratio,
        ocr_bbox=ocr_bbox,
        draw_bbox_config=draw_bbox_config,
        caption_model_processor=caption_model_processor,
        ocr_text=text,
        use_local_semantics=True,
        iou_threshold=config.omniparser.iou_threshold
    )
    
    # Save annotated image
    annotated_img = Image.open(BytesIO(base64.b64decode(annotated_img_base64)))
    annotated_path = results_dir / "annotated.png"
    annotated_img.save(annotated_path)
    
    # Save parsed content as JSON (with numpy conversion)
    save_json({
        "total_elements": len(parsed_content_list),
        "elements": parsed_content_list,
        "label_coordinates": label_coordinates
    }, results_dir / "parsed_content.json")
    
    if not parsed_content_list:
        return {"x": None, "y": None, "confidence": "low", 
                "reasoning": "No elements detected", "element": None,
                "annotated_image": str(annotated_path)}
    
    # GPT selects element
    selection = select_element(task, annotated_img_base64, parsed_content_list, api_key, config.api.model)
    element_id = selection.get('element_id')
    
    if element_id is None:
        return {"x": None, "y": None, "confidence": "low",
                "reasoning": selection.get('reasoning'), "element": None,
                "annotated_image": str(annotated_path)}
    
    # Calculate coordinates
    selected_element = parsed_content_list[element_id]
    bbox = selected_element['bbox']
    width, height = image.size
    
    # Convert bbox to pixels if in ratio format
    if max(bbox) <= 1.0:  # Ratio format
        bbox_pixels = [bbox[0] * width, bbox[1] * height, bbox[2] * width, bbox[3] * height]
    else:
        bbox_pixels = bbox
    
    center_x = int((bbox_pixels[0] + bbox_pixels[2]) / 2)
    center_y = int((bbox_pixels[1] + bbox_pixels[3]) / 2)
    
    return {
        "x": center_x,
        "y": center_y,
        "confidence": selection.get('confidence'),
        "reasoning": selection.get('reasoning'),
        "element": selected_element,
        "element_id": element_id,
        "annotated_image": str(annotated_path)
    }
