"""Editable product presentation. Preserve the former catalogue on upgrade."""
from alembic import op
import sqlalchemy as sa

revision = "18e2b931c47a"
down_revision = "79b0cd5cb467"
branch_labels = None
depends_on = None

DEFAULTS = {'animation-kit': {'features': ['Lên storyboard từ kịch bản có sẵn',
                                'Chia mỗi cảnh thành các nhịp hành động',
                                'Lập bảng kiểm bố cục và ánh sáng',
                                'Theo dõi chuyển động của từng cảnh'],
                   'media': [],
                   'needs': ['Trợ lý AI có hỗ trợ skill', 'Kịch bản phim hoạt hình của bạn']},
 'sakai-studio': {'features': ['Đọc chữ trên hình hoặc chuyển giọng nói thành tệp SRT',
                               'Dịch từng câu và sửa trực tiếp trong bảng',
                               'Xóa chữ cũ, phục hồi nền và chèn bản dịch',
                               'Phân vai và tạo giọng cho từng nhân vật'],
                  'media': [{'kind': 'image', 'src': '/xoa-phu-de.webp', 'title': 'Màn hình Xóa phụ đề'},
                            {'kind': 'video',
                             'note': 'Khoanh vùng dòng chữ và nhận diện từng ký tự.',
                             'poster': '/review/ocr.jpg',
                             'simulated': True,
                             'src': '/review/ocr.mp4',
                             'title': 'Đọc chữ từ video'},
                            {'kind': 'video',
                             'note': 'Đổi lời thoại tiếng Trung sang tiếng Việt và nhấn từng từ.',
                             'poster': '/review/sub.jpg',
                             'simulated': True,
                             'src': '/review/sub.mp4',
                             'title': 'Dịch phụ đề'},
                            {'kind': 'video',
                             'note': 'Tách giọng nói và nhạc nền thành hai đường âm thanh.',
                             'poster': '/review/audio.jpg',
                             'simulated': True,
                             'src': '/review/audio.mp4',
                             'title': 'Tách âm thanh'}],
                  'needs': ['Máy tính Windows 10 hoặc Windows 11, bản 64 bit',
                            'Video hoặc âm thanh bạn được phép sử dụng']},
 'shorts-director': {'features': ['Lập danh sách cảnh quay từ một chủ đề',
                                  'Viết lời thoại theo thời lượng bạn chọn',
                                  'Gợi ý góc máy cho từng cảnh',
                                  'Chia nhịp cắt hợp với người xem'],
                     'media': [],
                     'needs': ['Trợ lý AI có hỗ trợ skill', 'Chủ đề, thời lượng và đối tượng xem của video']}}


def upgrade():
    op.add_column("products", sa.Column("showcase", sa.JSON(), nullable=False, server_default="{}"))
    products = sa.table("products", sa.column("slug", sa.String), sa.column("showcase", sa.JSON))
    for slug, data in DEFAULTS.items():
        op.get_bind().execute(products.update().where(products.c.slug == slug).values(showcase=data))


def downgrade():
    op.drop_column("products", "showcase")
