<template>
  <div class="dashboard-container">
    <!-- Thanh trạng thái đầu trang -->

    <!-- Thanh thống kê hiện đại -->
    <div class="modern-stats-header">
      <StatusBar />
      <StatsOverviewComponent :basic-stats="basicStats" />
    </div>

    <!-- Khu vực nội dung chính bố cục Grid -->
    <div class="dashboard-grid">
      <!-- Module thống kê cuộc gọi - Chiếm lưới 2x1 -->
      <CallStatsComponent :loading="loading" ref="callStatsRef" />

      <!-- Phân tích hoạt động người dùng - Chiếm lưới 1x1 -->
      <div class="grid-item user-stats">
        <UserStatsComponent
          :user-stats="allStatsData?.users"
          :loading="loading"
          ref="userStatsRef"
        />
      </div>

      <!-- Phân tích AI Agent - Chiếm lưới 1x1 -->
      <div class="grid-item agent-stats">
        <AgentStatsComponent
          :agent-stats="allStatsData?.agents"
          :loading="loading"
          ref="agentStatsRef"
        />
      </div>

      <!-- Giám sát gọi công cụ - Chiếm lưới 1x1 -->
      <div class="grid-item tool-stats">
        <ToolStatsComponent
          :tool-stats="allStatsData?.tools"
          :loading="loading"
          ref="toolStatsRef"
        />
      </div>

      <!-- Tình hình sử dụng kho kiến thức - Chiếm lưới 1x1 -->
      <div class="grid-item knowledge-stats">
        <KnowledgeStatsComponent
          :knowledge-stats="allStatsData?.knowledge"
          :loading="loading"
          ref="knowledgeStatsRef"
        />
      </div>

      <!-- Lịch sử hội thoại - Chiếm lưới 1x1 -->
      <div class="grid-item conversations">
        <a-card class="conversations-section" title="Lịch sử hội thoại" :loading="loading">
          <template #extra>
            <a-space>
              <a-input
                v-model:value="filters.user_id"
                placeholder="ID Người dùng"
                size="small"
                style="width: 120px"
                @change="handleFilterChange"
              />
              <a-select
                v-model:value="filters.status"
                placeholder="Trạng thái"
                size="small"
                style="width: 100px"
                @change="handleFilterChange"
              >
                <a-select-option value="active">Hoạt động</a-select-option>
                <a-select-option value="deleted">Đã xóa</a-select-option>
                <a-select-option value="all">Tất cả</a-select-option>
              </a-select>
              <a-button size="small" @click="loadConversations" :loading="loading">
                Làm mới
              </a-button>
              <a-button size="small" @click="feedbackModal.show()">
                Chi tiết phản hồi
              </a-button>
            </a-space>
          </template>

          <a-table
            :columns="conversationColumns"
            :data-source="conversations"
            :loading="loading"
            :pagination="conversationPagination"
            @change="handleTableChange"
            row-key="thread_id"
            size="small"
          >
            <template #bodyCell="{ column, record }">
              <template v-if="column.key === 'title'">
                <a @click="handleViewDetail(record)" class="conversation-title" :class="{ 'loading': loadingDetail }">{{ record.title || 'Hội thoại chưa đặt tên' }}</a>
              </template>
              <template v-if="column.key === 'status'">
                <a-tag :color="record.status === 'active' ? 'green' : 'red'" size="small">
                  {{ record.status === 'active' ? 'Hoạt động' : 'Đã xóa' }}
                </a-tag>
              </template>
              <template v-if="column.key === 'updated_at'">
                <span class="time-text">{{ formatDate(record.updated_at) }}</span>
              </template>
              <template v-if="column.key === 'actions'">
                <a-button type="link" size="small" @click="handleViewDetail(record)" :loading="loadingDetail">
                  Chi tiết
                </a-button>
              </template>
            </template>
          </a-table>
        </a-card>
      </div>
    </div>

    <!-- Modal phản hồi -->
    <FeedbackModalComponent ref="feedbackModal" />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { message } from 'ant-design-vue'
import { dashboardApi } from '@/apis/dashboard_api'
import dayjs, { parseToShanghai } from '@/utils/time'

// Import component con
import StatusBar from '@/components/StatusBar.vue'
import UserStatsComponent from '@/components/dashboard/UserStatsComponent.vue'
import ToolStatsComponent from '@/components/dashboard/ToolStatsComponent.vue'
import KnowledgeStatsComponent from '@/components/dashboard/KnowledgeStatsComponent.vue'
import AgentStatsComponent from '@/components/dashboard/AgentStatsComponent.vue'
import CallStatsComponent from '@/components/dashboard/CallStatsComponent.vue'
import StatsOverviewComponent from '@/components/dashboard/StatsOverviewComponent.vue'
import FeedbackModalComponent from '@/components/dashboard/FeedbackModalComponent.vue'

// Tham chiếu component
const feedbackModal = ref(null)

// Dữ liệu thống kê - Sử dụng cấu trúc reactive mới
const basicStats = ref({})
const allStatsData = ref({
  users: null,
  tools: null,
  knowledge: null,
  agents: null
})

// Bộ lọc
const filters = reactive({
  user_id: '',
  agent_id: '',
  status: 'active',
})

// Danh sách hội thoại
const conversations = ref([])
const loading = ref(false)
const loadingDetail = ref(false)

// Tham chiếu component con thống kê cuộc gọi
const callStatsRef = ref(null)

// Phân trang
const conversationPagination = reactive({
  current: 1,
  pageSize: 8,
  total: 0,
  showSizeChanger: false,
  showQuickJumper: false,
  showTotal: (total, range) => `${range[0]}-${range[1]} / ${total}`,
})

// Định nghĩa cột bảng
const conversationColumns = [
  {
    title: 'Tiêu đề hội thoại',
    dataIndex: 'title',
    key: 'title',
    ellipsis: true,
  },
  {
    title: 'Người dùng',
    dataIndex: 'user_id',
    key: 'user_id',
    width: '80px',
    ellipsis: true,
  },
  {
    title: 'Số tin nhắn',
    dataIndex: 'message_count',
    key: 'message_count',
    width: '60px',
    align: 'center',
  },
  {
    title: 'Trạng thái',
    dataIndex: 'status',
    key: 'status',
    width: '70px',
    align: 'center',
  },
  {
    title: 'Thời gian cập nhật',
    dataIndex: 'updated_at',
    key: 'updated_at',
    width: '120px',
  },
  {
    title: 'Thao tác',
    key: 'actions',
    width: '60px',
    align: 'center',
  },
]

// Tham chiếu component con
const userStatsRef = ref(null)
const toolStatsRef = ref(null)
const knowledgeStatsRef = ref(null)
const agentStatsRef = ref(null)

// Tải dữ liệu thống kê - Sử dụng gọi API song song
const loadAllStats = async () => {
  loading.value = true
  try {
    // Sử dụng gọi API song song để lấy tất cả dữ liệu thống kê
    const response = await dashboardApi.getAllStats()

    // Cập nhật dữ liệu thống kê cơ bản
    basicStats.value = response.basic

    // Cập nhật dữ liệu thống kê chi tiết
    allStatsData.value = {
      users: response.users,
      tools: response.tools,
      knowledge: response.knowledge,
      agents: response.agents
    }

    console.log('Tải dữ liệu Dashboard hoàn tất:', response)
    message.success('Tải dữ liệu thành công')
  } catch (error) {
    console.error('Tải dữ liệu thống kê thất bại:', error)
    message.error('Tải dữ liệu thống kê thất bại')

    // Nếu yêu cầu song song thất bại, thử tải riêng dữ liệu cơ bản
    try {
      const basicResponse = await dashboardApi.getStats()
      basicStats.value = basicResponse
      message.warning('Tải dữ liệu chi tiết thất bại, chỉ hiển thị thống kê cơ bản')
    } catch (basicError) {
      console.error('Tải dữ liệu thống kê cơ bản cũng thất bại:', basicError)
      message.error('Không thể tải bất kỳ dữ liệu thống kê nào')
    }
  } finally {
    loading.value = false
  }
}

// Giữ lại hàm loadStats cũ để tương thích mã cũ
const loadStats = loadAllStats

// Tải danh sách hội thoại
const loadConversations = async () => {
  try {
    const params = {
      user_id: filters.user_id || undefined,
      agent_id: filters.agent_id || undefined,
      status: filters.status,
      limit: conversationPagination.pageSize,
      offset: (conversationPagination.current - 1) * conversationPagination.pageSize,
    }

    const response = await dashboardApi.getConversations(params)
    conversations.value = response
    // Note: Do backend không trả về tổng số, tạm thời đặt là độ dài dữ liệu hiện tại
    conversationPagination.total = response.length
  } catch (error) {
    console.error('Tải danh sách hội thoại thất bại:', error)
    message.error('Tải danh sách hội thoại thất bại')
  }
}

// Định dạng ngày tháng
const formatDate = (dateString) => {
  if (!dateString) return '-'
  const parsed = parseToShanghai(dateString)
  if (!parsed) return '-'
  const now = dayjs().tz('Asia/Shanghai')
  const diffDays = now.startOf('day').diff(parsed.startOf('day'), 'day')

  if (diffDays === 0) {
    return parsed.format('HH:mm')
  }
  if (diffDays === 1) {
    return 'Hôm qua'
  }
  if (diffDays < 7) {
    return `${diffDays} ngày trước`
  }
  return parsed.format('MM-DD')
}

// Xem chi tiết hội thoại
const handleViewDetail = async (record) => {
  try {
    loadingDetail.value = true
    const detail = await dashboardApi.getConversationDetail(record.thread_id)
    console.log(detail)
  } catch (error) {
    console.error('Lấy chi tiết hội thoại thất bại:', error)
    message.error('Lấy chi tiết hội thoại thất bại')
  } finally {
    loadingDetail.value = false
  }
}

// Xử lý thay đổi bộ lọc
const handleFilterChange = () => {
  conversationPagination.current = 1
  loadConversations()
}

// Xử lý thay đổi bảng
const handleTableChange = (pag) => {
  conversationPagination.current = pag.current
  conversationPagination.pageSize = pag.pageSize
  loadConversations()
}


// Hàm dọn dẹp - Dọn dẹp tất cả instance biểu đồ của component con
const cleanupCharts = () => {
  if (userStatsRef.value?.cleanup) userStatsRef.value.cleanup()
  if (toolStatsRef.value?.cleanup) userStatsRef.value.cleanup()
  if (knowledgeStatsRef.value?.cleanup) knowledgeStatsRef.value.cleanup()
  if (agentStatsRef.value?.cleanup) agentStatsRef.value.cleanup()
  if (callStatsRef.value?.cleanup) callStatsRef.value.cleanup()
}

// Khởi tạo
onMounted(() => {
  loadAllStats()
  loadConversations()
})

// Dọn dẹp biểu đồ khi hủy component
onUnmounted(() => {
  cleanupCharts()
})
</script>

<style scoped lang="less">

.dashboard-container {
  // padding: 0 24px 24px 24px;
  background-color: var(--gray-25);
  min-height: calc(100vh - 64px);
  overflow-x: hidden;
}

// Bố cục lưới đặc thù của Dashboard
.dashboard-grid {
  display: grid;
  padding: 16px;
  grid-template-columns: 1fr 1fr 1fr;
  grid-template-rows: auto auto;
  gap: 16px;
  margin-bottom: 24px;
  min-height: 600px;

  .grid-item {
    border-radius: 8px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    min-height: 300px;
    background-color: transparent;
    border: none;
    transition: all 0.2s ease;

    &:hover {
      .conversations-section,
      .call-stats-section {
        border-color: var(--gray-200);
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1);
      }
    }

    // Bố cục trang lớn: Hàng đầu 2x1 + 1x1, hàng hai 3x1x1
    &.call-stats {
      grid-column: 1 / 3;
      grid-row: 1 / 2;
      min-height: 400px;
    }

    &.user-stats {
      grid-column: 3 / 4;
      grid-row: 1 / 2;
      min-height: 400px;
    }

    &.agent-stats {
      grid-column: 1 / 2;
      grid-row: 2 / 3;
      min-height: 350px;
    }

    &.tool-stats {
      grid-column: 2 / 3;
      grid-row: 2 / 3;
      min-height: 350px;
    }

    &.knowledge-stats {
      grid-column: 3 / 4;
      grid-row: 2 / 3;
      min-height: 350px;
    }

    &.conversations {
      grid-column: 1 / 4;
      grid-row: 3 / 4;
      min-height: 300px;
    }
  }
}

// Style thẻ đặc thù của Dashboard
.conversations-section,
.call-stats-section {
  background-color: var(--gray-0);
  border: 1px solid var(--gray-200);
  border-radius: 12px;
  transition: all 0.2s ease;
  box-shadow: none;

  &:hover {
    background-color: var(--gray-25);
    border-color: var(--gray-200);
    box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.1);
  }

  :deep(.ant-card-head) {
    border-bottom: 1px solid var(--gray-200);
    min-height: 56px;
    padding: 0 20px;
    background-color: var(--gray-0);

    .ant-card-head-title {
      font-size: 16px;
      font-weight: 600;
      color: var(--gray-1000);
    }
  }

  :deep(.ant-card-body) {
    padding: 16px 20px;
    background-color: var(--gray-0);
  }

  :deep(.ant-card-extra) {
    .ant-space {
      gap: 8px;
    }
  }
}

// Style placeholder đặc thù của Dashboard
.placeholder-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 200px;
  color: var(--gray-600);

  .placeholder-icon {
    width: 64px;
    height: 64px;
    background-color: var(--gray-100);
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 16px;

    .icon {
      width: 32px;
      height: 32px;
      color: var(--gray-500);
    }
  }

  .placeholder-text {
    font-size: 18px;
    font-weight: 600;
    color: var(--gray-800);
    margin-bottom: 8px;
  }

  .placeholder-subtitle {
    font-size: 14px;
    color: var(--gray-600);
  }
}

// Style lịch sử hội thoại đặc thù của Dashboard
.conversations-section {
  .conversation-title {
    color: var(--main-500);
    text-decoration: none;
    font-weight: 500;
    font-size: 13px;
    transition: color 0.2s ease;

    &:hover {
      color: var(--main-600);
      text-decoration: underline;
    }
  }

  .time-text {
    color: var(--gray-600);
    font-size: 12px;
  }
}

// Style module thống kê cuộc gọi
.call-stats-section {
  .call-stats-container {
    .call-summary {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 16px;
      margin-bottom: 24px;

      .summary-card {
        background: linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%);
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 12px;
        text-align: center;

        .summary-value {
          font-size: 16px;
          font-weight: 600;
          color: #1e293b;
          margin-bottom: 4px;
        }

        .summary-label {
          font-size: 11px;
          color: #64748b;
          font-weight: 500;
        }
      }
    }

    .chart-container {
      .chart {
        width: 100%;
        height: 280px;
        border-radius: 8px;
        overflow: hidden;
      }
    }
  }

  :deep(.ant-card-extra) {
    .ant-space {
      gap: 8px;
    }
  }
}

// Thiết kế responsive đặc thù của Dashboard
@media (max-width: 1200px) {
  .dashboard-grid {
    grid-template-columns: 1fr 1fr;
    grid-template-rows: auto auto auto;
    gap: 16px;

    .grid-item {
      // Bố cục trang nhỏ: Hàng đầu 2x1, hàng hai và ba mỗi hàng 2x1x1
      &.call-stats {
        grid-column: 1 / 3;
        grid-row: 1 / 2;
        min-height: 350px;
      }

      &.user-stats {
        grid-column: 1 / 2;
        grid-row: 2 / 3;
        min-height: 300px;
      }

      &.agent-stats {
        grid-column: 2 / 3;
        grid-row: 2 / 3;
        min-height: 300px;
      }

      &.tool-stats {
        grid-column: 1 / 2;
        grid-row: 3 / 4;
        min-height: 300px;
      }

      &.knowledge-stats {
        grid-column: 2 / 3;
        grid-row: 3 / 4;
        min-height: 300px;
      }

      &.conversations {
        grid-column: 1 / 3;
        grid-row: 4 / 5;
        min-height: 300px;
      }
    }
  }
}

@media (max-width: 768px) {
  .dashboard-container {
    padding: 16px;
  }

  .dashboard-grid {
    grid-template-columns: 1fr;
    gap: 12px;

    .grid-item {
      &.call-stats,
      &.agent-stats,
      &.user-stats,
      &.tool-stats,
      &.knowledge-stats,
      &.conversations {
        grid-column: 1 / 2;
        grid-row: auto;
        min-height: 300px;
      }
    }
  }

  .call-stats-section {
    .call-stats-container {
      .call-summary {
        grid-template-columns: repeat(2, 1fr);
        gap: 12px;

        .summary-card {
          padding: 12px;

          .summary-value {
            font-size: 18px;
          }

          .summary-label {
            font-size: 11px;
          }
        }
      }

      .chart-container {
        .chart {
          height: 200px;
        }
      }
    }
  }

  .placeholder-content {
    height: 150px;

    .placeholder-icon {
      width: 48px;
      height: 48px;
      margin-bottom: 12px;

      .icon {
        width: 24px;
        height: 24px;
      }
    }

    .placeholder-text {
      font-size: 16px;
    }

    .placeholder-subtitle {
      font-size: 12px;
    }
  }
}
</style>
