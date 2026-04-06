"""Browser management and action execution"""

from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from agent.vision.omniparser import analyze_with_omniparser, image_to_base64
from agent.thinking.output import ThinkingOutput, console
from rich.prompt import Prompt
import time


class BrowserExecutor:
    """Manages browser and executes actions."""

    def __init__(self, config, results_dir):
        """Initialize browser executor."""
        self.config = config
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.browser = None
        self.page = None
        self.playwright = None
        self.visual_feedback = getattr(config.browser, 'visual_feedback', True)
        self.slow_mo = getattr(config.browser, 'slow_mo', 0)
        # Track last cursor position
        self.last_cursor_x = self.config.browser.viewport_width // 2
        self.last_cursor_y = self.config.browser.viewport_height // 2
    
    def start(self, url):
        """Start browser and navigate to URL."""
        self.playwright = sync_playwright().start()

        # Select browser based on config
        browser_type = self.config.browser.browser_type.lower()
        if browser_type == 'firefox':
            browser_launcher = self.playwright.firefox
        elif browser_type == 'webkit':
            browser_launcher = self.playwright.webkit
        else:  # default to chromium
            browser_launcher = self.playwright.chromium

        # Prepare launch arguments
        launch_args = {
            'headless': self.config.browser.headless,
            'slow_mo': self.slow_mo
        }

        # Add Chrome profile if specified
        user_data_dir = getattr(self.config.browser, 'user_data_dir', None)
        if user_data_dir and user_data_dir != 'null':
            console.print(f"[cyan]🔐 Using Chrome profile:[/cyan] {user_data_dir}\n")
            launch_args['channel'] = 'chrome'  # Use installed Chrome
            launch_args['args'] = [f'--user-data-dir={user_data_dir}']

        # Add stealth mode arguments to avoid bot detection
        stealth_mode = getattr(self.config.browser, 'stealth_mode', False)
        if stealth_mode:
            console.print("[cyan]🥷 Stealth mode enabled[/cyan]\n")
            if 'args' not in launch_args:
                launch_args['args'] = []
            launch_args['args'].extend([
                '--disable-blink-features=AutomationControlled',  # Hide automation
                '--disable-dev-shm-usage',
                '--no-sandbox',
                '--disable-web-security',
                '--disable-features=IsolateOrigins,site-per-process'
            ])

        self.browser = browser_launcher.launch(**launch_args)

        # Create page with viewport
        self.page = self.browser.new_page(viewport={
            'width': self.config.browser.viewport_width,
            'height': self.config.browser.viewport_height
        })

        # Additional stealth: override navigator properties
        if stealth_mode:
            self.page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => false
                });
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['en-US', 'en']
                });
            """)

        # Inject visual feedback scripts if enabled
        if self.visual_feedback:
            self._inject_visual_styles()

        # Navigate
        console.print(f"[blue]📍 Navigating to:[/blue] {url}\n")
        if not url.startswith('http'):
            url = 'https://' + url
        self.page.goto(url, wait_until='domcontentloaded', timeout=self.config.browser.timeout)
        self.page.wait_for_timeout(2000)
    
    def stop(self, auto_close=False):
        """Stop browser."""
        if not auto_close and self.page:
            console.print("[cyan]Browser will stay open. Press Ctrl+C to close.[/cyan]\n")
            try:
                input("Press Enter to close browser...")
            except:
                pass
        
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()
    
    def save_screenshot(self, name):
        """Save screenshot and return PIL Image (without overlays)."""
        screenshot_path = self.results_dir / f"{name}.png"

        # Hide overlays before screenshot
        self._hide_overlays()
        self.page.wait_for_timeout(100)

        # Take screenshot
        self.page.screenshot(path=str(screenshot_path))

        # Show overlays after screenshot
        self._show_overlays()

        return Image.open(screenshot_path), str(screenshot_path)

    def _inject_visual_styles(self):
        """Inject CSS and JavaScript for visual feedback."""
        # Get viewport center for initial cursor position
        center_x = self.config.browser.viewport_width // 2
        center_y = self.config.browser.viewport_height // 2

        self.page.add_init_script(f"""
            // Add global styles for visual feedback
            const style = document.createElement('style');
            style.id = 'omniparser-visual-styles';
            style.textContent = `
                @keyframes omni-pulse {{
                    0%, 100% {{ transform: translate(-4px, -4px) scale(1); opacity: 1; }}
                    50% {{ transform: translate(-4px, -4px) scale(1.05); opacity: 0.95; }}
                }}

                .omni-cursor {{
                    position: fixed;
                    width: 19px;
                    height: 20px;
                    pointer-events: none;
                    z-index: 999999;
                    transform: translate(-4px, -4px);
                    filter: drop-shadow(0px 2px 5px rgba(0,0,0,0.4));
                    transition: left 0.12s cubic-bezier(0.25, 0.46, 0.45, 0.94),
                                top 0.12s cubic-bezier(0.25, 0.46, 0.45, 0.94);
                    animation: omni-pulse 2s ease-in-out infinite;
                }}

                .omni-cursor svg {{
                    width: 100%;
                    height: 100%;
                }}

                .omni-action-label {{
                    position: fixed;
                    background: rgba(230, 0, 126, 0.15);
                    backdrop-filter: blur(8px);
                    -webkit-backdrop-filter: blur(8px);
                    border: 0.5px solid rgba(230, 0, 126, 0.2);
                    color: #E6007E;
                    padding: 8px 16px;
                    border-radius: 100px;
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Arial, sans-serif;
                    font-size: 14px;
                    font-weight: 600;
                    z-index: 9999999;
                    pointer-events: none;
                    box-shadow: 0 2px 12px rgba(230, 0, 126, 0.2);
                    white-space: nowrap;
                    transition: left 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94),
                                top 0.4s cubic-bezier(0.25, 0.46, 0.45, 0.94);
                }}

                .omni-bbox-highlight {{
                    position: fixed;
                    border: 2px solid rgba(230, 0, 126, 0.6);
                    background: rgba(230, 0, 126, 0.08);
                    z-index: 999998;
                    pointer-events: none;
                    box-shadow: 0 0 12px rgba(230, 0, 126, 0.25);
                }}

                .omni-overlay-hidden {{
                    display: none !important;
                }}
            `;

            // Wait for DOM to be ready
            if (document.head) {{
                document.head.appendChild(style);
            }} else {{
                document.addEventListener('DOMContentLoaded', () => {{
                    document.head.appendChild(style);
                }});
            }}

            // Create persistent cursor and label elements
            window.omniCreateOverlays = function() {{
                // Remove existing if any
                const existingCursor = document.getElementById('omni-cursor');
                const existingLabel = document.getElementById('omni-action-label');
                if (existingCursor) existingCursor.remove();
                if (existingLabel) existingLabel.remove();

                // Create cursor at center of viewport
                const cursor = document.createElement('div');
                cursor.id = 'omni-cursor';
                cursor.className = 'omni-cursor';
                cursor.style.left = '{center_x}px';
                cursor.style.top = '{center_y}px';
                cursor.innerHTML = `
                    <svg width="19" height="20" viewBox="0 0 19 20" xmlns="http://www.w3.org/2000/svg">
                        <path d="M5.24642 17.8608C5.71901 19.2924 7.68309 19.4461 8.37257 18.1053L11.3446 12.3258L17.3841 9.92556C18.7851 9.36874 18.8218 7.399 17.4424 6.79041L2.38979 0.149082C1.0421 -0.445526 -0.372499 0.838488 0.0892372 2.2373L5.24642 17.8608Z"
                              fill="#000000"
                              stroke="white"
                              stroke-width="1"
                              stroke-linecap="round"
                              stroke-linejoin="round" />
                    </svg>
                `;
                document.body.appendChild(cursor);

                // Create label at center (bottom-left of cursor)
                const label = document.createElement('div');
                label.id = 'omni-action-label';
                label.className = 'omni-action-label';
                label.style.left = '{center_x + 15}px';
                label.style.top = '{center_y + 20}px';
                label.innerHTML = '<span style="display:inline-flex;align-items:center;gap:6px;"><svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="10" opacity="0.3"/><circle cx="12" cy="8" r="2"/><path d="M12 14c-3 0-5 2-5 4h10c0-2-2-4-5-4z"/></svg><span>준비</span></span>';
                document.body.appendChild(label);
            }};

            // Update cursor and label position
            window.omniUpdateCursor = function(x, y, text) {{
                let cursor = document.getElementById('omni-cursor');
                let label = document.getElementById('omni-action-label');

                if (!cursor || !label) {{
                    window.omniCreateOverlays();
                    cursor = document.getElementById('omni-cursor');
                    label = document.getElementById('omni-action-label');
                }}

                cursor.style.left = x + 'px';
                cursor.style.top = y + 'px';

                label.innerHTML = text;
                label.style.left = (x + 15) + 'px';
                label.style.top = (y + 20) + 'px';
            }};

            // Hide all overlays (for screenshots)
            window.omniHideOverlays = function() {{
                const elements = document.querySelectorAll('.omni-cursor, .omni-action-label, .omni-bbox-highlight');
                elements.forEach(el => el.classList.add('omni-overlay-hidden'));
            }};

            // Show all overlays (after screenshots)
            window.omniShowOverlays = function() {{
                const elements = document.querySelectorAll('.omni-cursor, .omni-action-label, .omni-bbox-highlight');
                elements.forEach(el => el.classList.remove('omni-overlay-hidden'));
            }};

            // Initialize overlays when page loads
            if (document.body) {{
                window.omniCreateOverlays();
            }} else {{
                document.addEventListener('DOMContentLoaded', () => {{
                    window.omniCreateOverlays();
                }});
            }}
        """)

    def _make_icon(self, icon_type):
        """Generate SVG icon HTML."""
        icons = {
            'ready': '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="10" opacity="0.3"/><circle cx="12" cy="8" r="2"/><path d="M12 14c-3 0-5 2-5 4h10c0-2-2-4-5-4z"/></svg>',
            'search': '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/></svg>',
            'click': '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M10 2v7.5L4 14l2 2 4.5-6H18v-2z"/></svg>',
            'success': '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12l5 5L20 7"/></svg>',
            'keyboard': '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="2" y="6" width="20" height="12" rx="2" opacity="0.3"/><rect x="6" y="10" width="2" height="2"/><rect x="10" y="10" width="2" height="2"/><rect x="14" y="10" width="2" height="2"/><rect x="6" y="14" width="10" height="2"/></svg>',
            'enter': '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M19 12H5m7 7l-7-7 7-7"/></svg>',
            'error': '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><path d="M8 8l8 8m0-8l-8 8"/></svg>',
            'lock': '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M7 11V7a5 5 0 0110 0v4" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
            'edit': '<svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor"><path d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 000-1.41l-2.34-2.34a1 1 0 00-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>',
        }
        return icons.get(icon_type, '')

    def _make_label(self, icon, text):
        """Create label with icon and text."""
        icon_svg = self._make_icon(icon)
        # Escape single quotes in text for JavaScript
        text = text.replace("'", "\\'")
        return f'<span style="display:inline-flex;align-items:center;gap:6px;">{icon_svg}<span>{text}</span></span>'

    def _update_cursor(self, x, y, action_text):
        """Update cursor position and action label."""
        if not self.visual_feedback:
            return

        # Track the cursor position
        self.last_cursor_x = x
        self.last_cursor_y = y

        try:
            # Escape quotes for JavaScript
            action_text_escaped = action_text.replace("'", "\\'").replace('"', '\\"')
            self.page.evaluate(f"""
                if (window.omniUpdateCursor) {{
                    window.omniUpdateCursor({x}, {y}, `{action_text_escaped}`);
                }}
            """)
        except:
            pass

    def _update_label(self, action_text):
        """Update only the label text without moving the cursor."""
        if not self.visual_feedback:
            return

        try:
            # Escape quotes for JavaScript
            action_text_escaped = action_text.replace("'", "\\'").replace('"', '\\"')
            self.page.evaluate(f"""
                if (window.omniUpdateCursor) {{
                    window.omniUpdateCursor({self.last_cursor_x}, {self.last_cursor_y}, `{action_text_escaped}`);
                }}
            """)
        except:
            pass

    def _highlight_bbox(self, bbox, color='#E6007E'):
        """Highlight bounding box."""
        if not self.visual_feedback:
            return

        # bbox is [x1, y1, x2, y2]
        if isinstance(bbox, dict):
            bbox = bbox.get('bbox', [])

        if len(bbox) >= 4:
            x1, y1, x2, y2 = bbox[:4]
            width = x2 - x1
            height = y2 - y1

            self.page.evaluate(f"""
                // Remove old bbox if exists
                const oldBox = document.getElementById('omni-bbox');
                if (oldBox) oldBox.remove();

                const box = document.createElement('div');
                box.id = 'omni-bbox';
                box.className = 'omni-bbox-highlight';
                box.style.left = '{x1}px';
                box.style.top = '{y1}px';
                box.style.width = '{width}px';
                box.style.height = '{height}px';
                box.style.borderColor = '{color}';
                box.style.background = '{color}22';
                box.style.boxShadow = '0 0 10px ' + '{color}80';
                document.body.appendChild(box);
            """)

    def _clear_bbox(self):
        """Clear bbox highlight."""
        if not self.visual_feedback:
            return

        try:
            self.page.evaluate("""
                const box = document.getElementById('omni-bbox');
                if (box) box.remove();
            """)
        except:
            pass

    def _hide_overlays(self):
        """Hide all overlays (for screenshots)."""
        if not self.visual_feedback:
            return

        try:
            self.page.evaluate("if (window.omniHideOverlays) window.omniHideOverlays();")
        except:
            pass

    def _show_overlays(self):
        """Show all overlays (after screenshots)."""
        if not self.visual_feedback:
            return

        try:
            self.page.evaluate("if (window.omniShowOverlays) window.omniShowOverlays();")
        except:
            pass
    
    def execute_action(self, action_type, target, value, step_num):
        """
        Execute an action using OmniParser.
        
        Returns (success, result_message)
        """
        ThinkingOutput.step(step_num, f"Executing {action_type.upper()}")
        
        # Capture screenshot
        image, _ = self.save_screenshot(f"step_{step_num:02d}_before")
        
        success = False
        result_message = ""
        
        try:
            if action_type == "click":
                success, result_message = self._execute_click(target, image, step_num)
            elif action_type == "type":
                success, result_message = self._execute_type(target, value, image, step_num)
            elif action_type == "press_key":
                success, result_message = self._execute_press_key(value)
            elif action_type == "scroll":
                success, result_message = self._execute_scroll(value)
            elif action_type == "wait":
                success, result_message = self._execute_wait(value)
            elif action_type == "request_input":
                success, result_message = self._execute_request_input(target, value, image, step_num)
            elif action_type == "abort":
                result_message = "Action aborted"
                ThinkingOutput.result(False, result_message)
            else:
                result_message = f"Unknown action type: {action_type}"
                ThinkingOutput.result(False, result_message)
        
        except Exception as e:
            result_message = f"Error executing {action_type}: {str(e)}"
            ThinkingOutput.error(result_message)
        
        # Save after screenshot
        self.save_screenshot(f"step_{step_num:02d}_after")
        
        return success, result_message
    
    def _execute_click(self, target, image, step_num):
        """Execute click action using OmniParser."""
        ThinkingOutput.thinking("Using OmniParser", f"Finding '{target}'")

        # Update label only (keep cursor in current position)
        self._update_label(self._make_label('search', f'{target} 찾는 중...'))

        result = analyze_with_omniparser(
            task=f"Click the {target}",
            image=image,
            api_key=self.config.api.openai_key,
            config=self.config,
            results_dir=self.results_dir / f"step_{step_num:02d}_omniparser"
        )

        if result.get('x') and result.get('y'):
            x, y = result['x'], result['y']
            ThinkingOutput.coordinates(
                x, y,
                element_id=result.get('element_id'),
                confidence=result.get('confidence')
            )

            # Visual feedback: move cursor to target and highlight bbox
            self._update_cursor(x, y, self._make_label('click', f'{target} 클릭 중'))
            if result.get('element'):
                self._highlight_bbox(result['element'].get('bbox', []))

            # Small delay to see visual feedback
            if self.visual_feedback:
                time.sleep(0.8)

            console.print(f"   [dim]Clicking at ({x}, {y})...[/dim]")
            self.page.mouse.click(x, y)

            # Update status
            self._update_cursor(x, y, self._make_label('success', f'{target} 클릭 완료'))
            self._clear_bbox()
            self.page.wait_for_timeout(1500)

            message = f"Clicked {target} at ({x}, {y})"
            ThinkingOutput.result(True, message)

            # Reset to ready
            self._update_cursor(x, y, self._make_label('ready', '준비'))
            return True, message
        else:
            self._update_label(self._make_label('error', f'{target}를 찾을 수 없음'))
            message = f"Could not find {target}"
            ThinkingOutput.result(False, message)
            time.sleep(1)
            self._update_label(self._make_label('ready', '준비'))
            return False, message

    def _execute_type(self, target, value, image, step_num):
        """Execute type action."""
        # Validate that value is provided
        if not value or value == "null":
            message = f"Cannot type into {target}: no value provided. Use 'request_input' action to get user input."
            ThinkingOutput.result(False, message)
            self._update_label(self._make_label('error', '값이 제공되지 않음'))
            time.sleep(1)
            self._update_label(self._make_label('ready', '준비'))
            return False, message

        ThinkingOutput.thinking("Using OmniParser", f"Finding '{target}'")
        self._update_label(self._make_label('search', f'{target} 찾는 중...'))

        # Click input field first
        result = analyze_with_omniparser(
            task=f"Click the {target}",
            image=image,
            api_key=self.config.api.openai_key,
            config=self.config,
            results_dir=self.results_dir / f"step_{step_num:02d}_omniparser"
        )

        if result.get('x') and result.get('y'):
            x, y = result['x'], result['y']
            ThinkingOutput.coordinates(x, y, element_id=result.get('element_id'))

            # Visual feedback: move to field and highlight
            self._update_cursor(x, y, self._make_label('keyboard', f'{target}에 입력 중'))
            if result.get('element'):
                self._highlight_bbox(result['element'].get('bbox', []))

            if self.visual_feedback:
                time.sleep(0.5)

            console.print(f"   [dim]Clicking at ({x}, {y})...[/dim]")
            self.page.mouse.click(x, y)
            self.page.wait_for_timeout(500)

            # Show typing indicator
            self._update_cursor(x, y, self._make_label('keyboard', f'입력 중: {value}'))
            console.print(f"   [dim]Typing: {value}...[/dim]")
            self.page.keyboard.type(value, delay=100)  # 100ms delay between keystrokes
            self.page.wait_for_timeout(500)

            # Auto-press Enter after typing
            self._update_cursor(x, y, self._make_label('enter', '엔터 누르는 중'))
            console.print(f"   [dim]Pressing Enter...[/dim]")
            self.page.keyboard.press("Enter")
            self.page.wait_for_timeout(1000)

            # Complete
            self._update_cursor(x, y, self._make_label('success', f'{target} 입력 완료'))
            self._clear_bbox()
            self.page.wait_for_timeout(1000)

            message = f"Typed '{value}' into {target} and pressed Enter"
            ThinkingOutput.result(True, message)

            # Reset to ready
            self._update_cursor(x, y, self._make_label('ready', '준비'))
            return True, message
        else:
            self._update_label(self._make_label('error', f'{target}를 찾을 수 없음'))
            message = f"Could not find {target}"
            ThinkingOutput.result(False, message)
            time.sleep(1)
            self._update_label(self._make_label('ready', '준비'))
            return False, message

    def _execute_press_key(self, value):
        """Execute press key action."""
        console.print(f"   [dim]Pressing key: {value}...[/dim]")
        self.page.keyboard.press(value)
        self.page.wait_for_timeout(2000)
        
        message = f"Pressed {value}"
        ThinkingOutput.result(True, message)
        return True, message
    
    def _execute_scroll(self, value):
        """Execute scroll action."""
        direction = value or "down"
        amount = 500 if direction == "down" else -500
        
        console.print(f"   [dim]Scrolling {direction}...[/dim]")
        self.page.mouse.wheel(0, amount)
        self.page.wait_for_timeout(1000)
        
        message = f"Scrolled {direction}"
        ThinkingOutput.result(True, message)
        return True, message
    
    def _execute_wait(self, value):
        """Execute wait action."""
        duration = int(value) if value else 2000
        console.print(f"   [dim]Waiting {duration}ms...[/dim]")
        self.page.wait_for_timeout(duration)

        message = f"Waited {duration}ms"
        ThinkingOutput.result(True, message)
        return True, message

    def _execute_request_input(self, target, value, image, step_num):
        """Execute request input action - prompt user for input."""
        from rich.panel import Panel

        # Display what input is needed
        prompt_text = value if value else "user input"

        # Check if it's a sensitive field (password, credential, etc.)
        is_sensitive = any(keyword in prompt_text.lower() for keyword in ['password', 'credential', 'secret', 'token', 'key'])

        # Show panel explaining what's needed
        console.print()
        console.print(
            Panel(
                f"[yellow]⚠️  User Input Required[/yellow]\n\n"
                f"The automation needs: [cyan]{prompt_text}[/cyan]\n"
                f"Target field: [cyan]{target}[/cyan]",
                border_style="yellow",
                title="[bold]Input Request[/bold]"
            )
        )
        console.print()

        # Prompt user for input
        if is_sensitive:
            user_input = Prompt.ask(
                f"[cyan]🔒 Enter {prompt_text}[/cyan]",
                password=True
            )
        else:
            user_input = Prompt.ask(
                f"[cyan]✏️  Enter {prompt_text}[/cyan]"
            )

        if not user_input:
            message = f"No input provided for {prompt_text}"
            ThinkingOutput.result(False, message)
            return False, message

        # Use OmniParser to find the target input field
        console.print(f"\n[dim]💭 Using OmniParser to find '{target}'[/dim]\n")

        try:
            result = analyze_with_omniparser(
                task=f"Click the {target}",
                image=image,
                api_key=self.config.api.openai_key,
                config=self.config,
                results_dir=self.results_dir / f"step_{step_num:02d}_input_omniparser"
            )

            if result.get('x') and result.get('y'):
                x, y = result['x'], result['y']
                ThinkingOutput.coordinates(x, y, element_id=result.get('element_id'))

                # Visual feedback
                icon = "lock" if is_sensitive else "edit"
                self._update_cursor(x, y, self._make_label(icon, f'{prompt_text} 입력 중'))
                if result.get('element'):
                    self._highlight_bbox(result['element'].get('bbox', []))

                if self.visual_feedback:
                    time.sleep(0.5)

                # Click and type
                console.print(f"   [dim]Clicking at ({x}, {y})...[/dim]")
                self.page.mouse.click(x, y)
                self.page.wait_for_timeout(500)

                # Type the user input (show as masked if sensitive)
                display_value = "***" if is_sensitive else user_input
                self._update_cursor(x, y, self._make_label(icon, f'입력 중: {display_value}'))
                console.print(f"   [dim]Typing: {display_value}...[/dim]")
                self.page.keyboard.type(user_input, delay=100)  # 100ms delay between keystrokes
                self.page.wait_for_timeout(500)

                # Auto-press Enter after typing
                self._update_cursor(x, y, self._make_label('enter', '엔터 누르는 중'))
                console.print(f"   [dim]Pressing Enter...[/dim]")
                self.page.keyboard.press("Enter")
                self.page.wait_for_timeout(1000)

                # Complete
                self._update_cursor(x, y, self._make_label('success', f'{prompt_text} 입력 완료'))
                self._clear_bbox()
                self.page.wait_for_timeout(1000)

                message = f"Entered {prompt_text} into {target} and pressed Enter"
                ThinkingOutput.result(True, message)

                # Reset to ready
                self._update_cursor(x, y, self._make_label('ready', '준비'))
                return True, message
            else:
                message = f"Could not find input field: {target}"
                ThinkingOutput.result(False, message)
                return False, message

        except Exception as e:
            message = f"Failed to enter input: {str(e)}"
            ThinkingOutput.result(False, message)
            return False, message
