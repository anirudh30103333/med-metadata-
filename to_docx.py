import os
import sys

try:
    from docx import Document
except ImportError:
    os.system(sys.executable + " -m pip install python-docx")
    from docx import Document

def create_docx(txt_file, docx_file):
    doc = Document()
    
    # Add title
    doc.add_heading('OpenMDR Medical Metadata Pipeline', 0)
    
    with open(txt_file, 'r', encoding='utf-8') as f:
        content = f.read()
        
    paragraphs = content.split('\n\n')
    for p in paragraphs:
        if p.strip():
            # Make chapter headings bold/larger
            if p.strip().startswith(('1.', '2.', '3.')) and len(p.split('\n')[0]) < 100:
                doc.add_heading(p.strip().split('\n')[0], level=1)
                remaining = '\n'.join(p.strip().split('\n')[1:])
                if remaining:
                    doc.add_paragraph(remaining)
            elif p.strip().startswith(('1.1', '1.2', '1.3', '1.4', '2.1', '2.2', '2.3', '2.4', '3.1', '3.2', '3.3', '3.4', '3.5', '3.6')):
                doc.add_heading(p.strip(), level=2)
            else:
                doc.add_paragraph(p.strip())
                
    doc.save(docx_file)
    print(f"Successfully saved to {docx_file}")

if __name__ == '__main__':
    create_docx('Medical_Metadata_Report_Ch1_to_3.txt', 'Medical_Metadata_Report_Ch1_to_3.docx')
