import os
from playwright.sync_api import sync_playwright

user_data_dir = os.path.abspath('data/note_user_data')
with sync_playwright() as p:
    context = p.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        headless=False,
        args=['--disable-blink-features=AutomationControlled']
    )
    page = context.new_page()
    page.goto('https://editor.note.com/notes/n235b71ea07e0/edit/')
    page.wait_for_timeout(6000)
    
    for _ in range(3):
        page.keyboard.press('Escape')
        page.wait_for_timeout(500)
        
    # ブラウザのクリップボードまたは画像ドラッグ＆ドロップの代わりに、
    # noteエディタへの画像挿入は、input[type="file"] をプログラムで追加して発火させるのが最も確実。
    # ページ内に隠しinputを作成してファイルを設定するJavaScriptを実行する
    page.evaluate("""() => {
        const input = document.createElement('input');
        input.type = 'file';
        input.id = 'custom-image-input';
        input.multiple = true;
        input.accept = 'image/*';
        document.body.appendChild(input);
    }""")
    
    print('Custom file input injected into page.')
    
    # Playwrightでそのinputに3つの画像をセットする
    custom_input = page.locator('#custom-image-input')
    custom_input.set_input_files([
        os.path.abspath('static/images/products/jazz-winter-style.png'),
        os.path.abspath('static/images/products/jazz-winter-coat.png'),
        os.path.abspath('static/images/products/jazz-winter-shoes.png')
    ])
    print('Set files to custom input successfully!')
    
    page.wait_for_timeout(5000)
