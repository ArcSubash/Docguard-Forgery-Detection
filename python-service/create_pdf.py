import fitz
doc = fitz.open()
page = doc.new_page()
page.draw_rect(page.rect, color=(0,0,0), fill=(1,1,1))
page.insert_text((50, 50), "Hello PDF")
doc.save("test.pdf")
doc.close()
