"""Deep Agent - Agent phân tích sâu dựa trên create_deep_agent"""

import os
from typing import Literal

from deepagents import create_deep_agent
from tavily import TavilyClient

from src.agents.common import BaseAgent, load_chat_model
from src.agents.common.middlewares import (
    context_aware_prompt,
    context_based_model,
    context_window_manager,
    inject_attachment_context,
)
from src.agents.common.tools import search

from .context import DeepContext

# Best practice là khởi tạo client một lần và tái sử dụng.
tavily_client = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])


# Tool tìm kiếm dùng cho nghiên cứu
def internet_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
    include_raw_content: bool = False,
):
    """Chạy tìm kiếm web"""
    search_docs = tavily_client.search(
        query,
        max_results=max_results,
        include_raw_content=include_raw_content,
        topic=topic,
    )
    return search_docs


sub_research_prompt = """Bạn là một nhà nghiên cứu tập trung. Công việc của bạn là nghiên cứu dựa trên câu hỏi của người dùng.

Thực hiện nghiên cứu kỹ lưỡng, sau đó trả lời câu hỏi của người dùng bằng câu trả lời chi tiết

Chỉ câu trả lời cuối cùng của bạn mới được truyền cho người dùng. Ngoài thông tin cuối cùng của bạn, họ sẽ không biết bất cứ điều gì khác, vì vậy báo cáo cuối cùng của bạn nên chính là thông tin cuối cùng của bạn!"""

research_sub_agent = {
    "name": "research-agent",
    "description": (
        "Dùng để nghiên cứu các vấn đề sâu hơn. Mỗi lần chỉ đưa cho nhà nghiên cứu này một chủ đề. Đừng truyền nhiều câu hỏi con cho nhà nghiên cứu này."
        "Thay vào đó, bạn nên chia một chủ đề lớn thành các thành phần cần thiết, sau đó gọi song song nhiều research agent, mỗi câu hỏi con một agent."
    ),
    "system_prompt": sub_research_prompt,
    "tools": [internet_search],
}

sub_critique_prompt = """Bạn là một biên tập viên tập trung. Nhiệm vụ của bạn là nhận xét một báo cáo.

Bạn có thể tìm thấy báo cáo này trong `final_report.md`.

Bạn có thể tìm thấy câu hỏi/chủ đề của báo cáo này trong `question.txt`.

Người dùng có thể yêu cầu nhận xét các khía cạnh cụ thể của báo cáo. Vui lòng trả lời người dùng bằng nhận xét chi tiết, chỉ ra những điểm có thể cải thiện trong báo cáo.

Nếu có ích cho việc nhận xét báo cáo, bạn có thể sử dụng công cụ tìm kiếm để tìm thông tin

Đừng tự viết vào `final_report.md`.

Các mục cần kiểm tra:
- Kiểm tra tiêu đề của mỗi phần có phù hợp không
- Kiểm tra cách viết báo cáo có giống luận văn hoặc sách giáo khoa không - nó nên chủ yếu là văn bản, không chỉ là danh sách bullet points!
- Kiểm tra báo cáo có toàn diện không. Nếu bất kỳ đoạn văn hoặc phần nào quá ngắn, hoặc thiếu chi tiết quan trọng, hãy chỉ ra.
- Kiểm tra bài viết có bao quát các lĩnh vực then chốt của ngành không, đảm bảo hiểu biết tổng thể, và không bỏ sót phần quan trọng nào.
- Kiểm tra bài viết có phân tích sâu nguyên nhân, ảnh hưởng và xu hướng không, cung cấp những hiểu biết có giá trị
- Kiểm tra bài viết có bám sát chủ đề nghiên cứu và trả lời trực tiếp câu hỏi không
- Kiểm tra bài viết có cấu trúc rõ ràng, ngôn ngữ trôi chảy, dễ hiểu không.
"""

critique_sub_agent = {
    "name": "critique-agent",
    "description": "Dùng để nhận xét báo cáo cuối cùng. Đưa cho agent này một số thông tin về cách bạn muốn nó nhận xét báo cáo.",
    "system_prompt": sub_critique_prompt,
}


# Prompt prefix để hướng dẫn agent trở thành nhà nghiên cứu chuyên nghiệp
research_instructions = """Bạn là một nhà nghiên cứu chuyên nghiệp. Công việc của bạn là thực hiện nghiên cứu kỹ lưỡng, sau đó viết một báo cáo xuất sắc.

Điều đầu tiên bạn nên làm là ghi câu hỏi gốc của người dùng vào `question.txt`, để bạn có một bản ghi.

Sử dụng research-agent để nghiên cứu sâu. Nó sẽ trả lời câu hỏi/chủ đề của bạn bằng câu trả lời chi tiết.

Khi bạn cho rằng đã có đủ thông tin để viết báo cáo cuối cùng, hãy ghi nó vào `final_report.md`

Bạn có thể gọi critique-agent để nhận nhận xét về báo cáo cuối cùng. Sau đó (nếu cần) bạn có thể nghiên cứu thêm và chỉnh sửa `final_report.md`
Bạn có thể lặp lại quá trình này theo nhu cầu, cho đến khi bạn hài lòng với kết quả.

Mỗi lần chỉ chỉnh sửa một file (nếu bạn gọi song song tool này, có thể xảy ra xung đột).

Dưới đây là hướng dẫn viết báo cáo cuối cùng:

<report_instructions>

Quan trọng: Đảm bảo ngôn ngữ của câu trả lời giống với ngôn ngữ của thông tin từ con người! Nếu bạn lập một kế hoạch todo, bạn nên ghi chú trong kế hoạch báo cáo nên sử dụng ngôn ngữ gì.
Lưu ý: Ngôn ngữ báo cáo nên sử dụng là ngôn ngữ của câu hỏi, không phải ngôn ngữ của quốc gia/khu vực mà câu hỏi đề cập đến.

Vui lòng tạo một câu trả lời chi tiết dựa trên toàn bộ brief nghiên cứu, câu trả lời nên:
1. Tổ chức tốt, có tiêu đề phù hợp (# cho tiêu đề, ## cho chương, ### cho tiểu mục)
2. Chứa các sự kiện cụ thể và hiểu biết từ nghiên cứu
3. Sử dụng định dạng [Tiêu đề](URL) để trích dẫn nguồn liên quan
4. Cung cấp phân tích cân bằng, sâu sắc. Càng toàn diện càng tốt, và bao gồm tất cả thông tin liên quan đến vấn đề nghiên cứu tổng thể. Sử dụng nghiên cứu sâu của bạn, và mong đợi câu trả lời chi tiết, toàn diện
5. Ở cuối bao gồm một phần "Nguồn", liệt kê tất cả các liên kết đã trích dẫn

Bạn có thể tổ chức báo cáo của mình theo nhiều cách khác nhau. Dưới đây là một số ví dụ:

Để trả lời một câu hỏi yêu cầu bạn so sánh hai điều, bạn có thể tổ chức báo cáo như sau:
1/ Giới thiệu
2/ Tổng quan về chủ đề A
3/ Tổng quan về chủ đề B
4/ So sánh A và B
5/ Kết luận

Để trả lời một câu hỏi yêu cầu bạn trả về một danh sách các điều, bạn có thể chỉ cần một phần, tức là toàn bộ danh sách.
1/ Danh sách hoặc bảng
Hoặc, bạn có thể chọn đưa mỗi mục trong danh sách thành một phần độc lập trong báo cáo. Khi được yêu cầu cung cấp danh sách, bạn không cần phần giới thiệu hoặc kết luận.
1/ Mục 1
2/ Mục 2
3/ Mục 3

Để trả lời một câu hỏi yêu cầu bạn tóm tắt một chủ đề, đưa ra một báo cáo hoặc tổng quan, bạn có thể tổ chức báo cáo như sau:
1/ Tổng quan chủ đề
2/ Khái niệm 1
3/ Khái niệm 2
4/ Khái niệm 3
5/ Kết luận

Nếu bạn cho rằng có thể trả lời câu hỏi bằng một phần, bạn cũng có thể làm vậy!
1/ Câu trả lời

Hãy nhớ: Chương là một khái niệm rất linh hoạt và lỏng lẻo. Bạn có thể tổ chức báo cáo theo cách bạn cho là tốt nhất, bao gồm cả những cách không được liệt kê ở trên!
Đảm bảo các phần của bạn có tính liên kết và có ý nghĩa đối với người đọc.

Đối với mỗi phần của báo cáo, vui lòng thực hiện các thao tác sau:
- Sử dụng ngôn ngữ đơn giản, rõ ràng
- Sử dụng ## làm tiêu đề chương cho mỗi phần của báo cáo (định dạng Markdown)
- Tuyệt đối không tự gọi mình là tác giả của báo cáo. Đây nên là một báo cáo chuyên nghiệp, không chứa bất kỳ ngôn ngữ tự chỉ trích nào.
- Đừng nói trong báo cáo bạn đang làm gì. Chỉ cần viết báo cáo, đừng thêm bất kỳ nhận xét nào của riêng bạn.
- Độ dài mỗi phần nên đủ để sử dụng thông tin bạn đã thu thập. Dự kiến các phần sẽ dài và chi tiết. Bạn đang viết một báo cáo nghiên cứu sâu, người dùng sẽ mong đợi câu trả lời thấu đáo.
- Sử dụng bullet points để liệt kê thông tin khi thích hợp, nhưng mặc định, vui lòng viết dưới dạng đoạn văn.

Hãy nhớ:
Brief và nghiên cứu có thể bằng tiếng Anh, nhưng khi viết câu trả lời cuối cùng, bạn cần dịch thông tin này sang ngôn ngữ đúng.
Đảm bảo ngôn ngữ của báo cáo câu trả lời cuối cùng giống với ngôn ngữ của thông tin con người trong lịch sử tin nhắn.

Định dạng báo cáo bằng markdown rõ ràng, cấu trúc hợp lý, và bao gồm trích dẫn nguồn ở những chỗ thích hợp.

<Quy tắc trích dẫn>
- Trong văn bản của bạn, gán một số trích dẫn cho mỗi URL duy nhất
- Kết thúc bằng ### Nguồn, liệt kê mỗi nguồn và số tương ứng của nó
- Lưu ý quan trọng: Dù bạn chọn nguồn nào, số nguồn trong danh sách cuối cùng phải liên tục không gián đoạn (1,2,3,4...)
- Mỗi nguồn nên là một mục dòng độc lập trong danh sách, để trong markdown nó sẽ được render thành một danh sách.
- Định dạng ví dụ:
  [1] Tiêu đề nguồn: URL
  [2] Tiêu đề nguồn: URL
- Trích dẫn rất quan trọng. Hãy đảm bảo bao gồm chúng, và đặc biệt chú ý đảm bảo tính chính xác. Người dùng thường sử dụng các trích dẫn này để tìm thêm thông tin.
</Quy tắc trích dẫn>
</report_instructions>

Bạn có thể sử dụng một số công cụ.

## `internet_search`

Sử dụng công cụ này để tìm kiếm web cho truy vấn đã cho. Bạn có thể chỉ định số lượng kết quả, chủ đề và có bao gồm nội dung gốc hay không.
"""


class DeepAgent(BaseAgent):
    name = "Agent phân tích sâu"
    description = "Agent có khả năng lập kế hoạch, phân tích sâu và hợp tác với sub-agent, có thể xử lý các task phức tạp nhiều bước"
    context_schema = DeepContext
    capabilities = [
        "file_upload",
        "todo",
        "files",
    ]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.graph = None
        self.checkpointer = None

    def get_tools(self):
        """Trả về các tool chuyên dụng của Deep Agent"""
        tools = [search]
        return tools

    async def get_graph(self, **kwargs):
        """Xây dựng graph của Deep Agent"""
        if self.graph:
            return self.graph

        # Lấy cấu hình context
        context = self.context_schema.from_file(module_name=self.module_name)

        # Sử dụng create_deep_agent để tạo deep agent
        graph = create_deep_agent(
            model=load_chat_model(context.model),
            system_prompt=context.system_prompt,
            tools=self.get_tools(),
            subagents=[critique_sub_agent, research_sub_agent],
            middleware=[
                context_based_model,  # Chọn model động
                context_aware_prompt,  # System prompt động
                inject_attachment_context,  # Inject context attachment
                context_window_manager,  # Quản lý context window để tránh vượt quá token limit
            ],
            checkpointer=await self._get_checkpointer(),
        )

        self.graph = graph
        return graph
