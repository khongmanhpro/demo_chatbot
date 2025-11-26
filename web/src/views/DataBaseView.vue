<template>
  <div class="database-container layout-container">
    <HeaderComponent title="Kho Kiến Thức" :loading="state.loading">
      <template #actions>
        <a-button type="primary" @click="state.openNewDatabaseModel=true">
          Tạo Kho Kiến Thức Mới
        </a-button>
      </template>
    </HeaderComponent>

    <a-modal :open="state.openNewDatabaseModel" title="Tạo Kho Kiến Thức Mới" @ok="createDatabase" @cancel="cancelCreateDatabase" class="new-database-modal" width="800px">

      <!-- 知识库类型选择 -->
      <h3>Loại Kho Kiến Thức<span style="color: var(--error-color)">*</span></h3>
      <div class="kb-type-cards">
        <div
          v-for="(typeInfo, typeKey) in supportedKbTypes"
          :key="typeKey"
          class="kb-type-card"
          :class="{ active: newDatabase.kb_type === typeKey }"
          @click="handleKbTypeChange(typeKey)"
        >
          <div class="card-header">
            <component :is="getKbTypeIcon(typeKey)" class="type-icon" />
            <span class="type-title">{{ getKbTypeLabel(typeKey) }}</span>
          </div>
          <div class="card-description">{{ typeInfo.description }}</div>
          <div class="card-features">
            <span class="feature-tag">{{ getKbTypeFeature(typeKey) }}</span>
          </div>
        </div>
      </div>

      <!-- 类型说明 -->
      <!-- <div class="kb-type-guide" v-if="newDatabase.kb_type">
        <a-alert
          :message="getKbTypeDescription(newDatabase.kb_type)"
          :type="getKbTypeAlertType(newDatabase.kb_type)"
          show-icon
          style="margin: 12px 0;"
        />
      </div> -->

      <h3>Tên Kho Kiến Thức<span style="color: var(--error-color)">*</span></h3>
      <a-input v-model:value="newDatabase.name" placeholder="Nhập tên kho kiến thức mới" size="large" />

      <h3>Mô hình nhúng (Embedding Model)</h3>
      <a-select v-model:value="newDatabase.embed_model_name" :options="embedModelOptions" style="width: 100%;" size="large" />

      <!-- 仅对 LightRAG 提供语言选择和LLM选择 -->
      <div v-if="newDatabase.kb_type === 'lightrag'">
        <h3 style="margin-top: 20px;">Ngôn ngữ</h3>
        <a-select
          v-model:value="newDatabase.language"
          :options="languageOptions"
          style="width: 100%;"
          size="large"
          :dropdown-match-select-width="false"
        />

        <h3 style="margin-top: 20px;">Mô hình ngôn ngữ (LLM)</h3>
        <p style="color: var(--gray-700); font-size: 14px;">Có thể cấu hình mô hình ngôn ngữ trong phần cài đặt</p>
        <ModelSelectorComponent
          :model_spec="llmModelSpec"
          placeholder="Vui lòng chọn mô hình"
          @select-model="handleLLMSelect"
          size="large"
          style="width: 100%; height: 60px;"
        />
      </div>

      <h3 style="margin-top: 20px;">Mô tả kho kiến thức</h3>
      <p style="color: var(--gray-700); font-size: 14px;">Trong quy trình của Agent, mô tả này sẽ được sử dụng làm mô tả công cụ. Agent sẽ dựa vào tiêu đề và mô tả của kho kiến thức để chọn công cụ phù hợp. Vì vậy, mô tả càng chi tiết thì Agent càng dễ chọn đúng công cụ.</p>
      <a-textarea
        v-model:value="newDatabase.description"
        placeholder="Nhập mô tả cho kho kiến thức mới"
        :auto-size="{ minRows: 5, maxRows: 10 }"
      />

      <h3 style="margin-top: 20px;">Cài đặt quyền riêng tư</h3>
      <div class="privacy-config">
        <a-switch
          v-model:checked="newDatabase.is_private"
          checked-children="Riêng tư"
          un-checked-children="Công khai"
          size="default"
        />
        <span style="margin-left: 12px;">Đặt làm kho kiến thức riêng tư</span>
        <a-tooltip title="Trong thiết kế của một số Agent, có thể dựa vào cờ riêng tư để quyết định mô hình và chiến lược nào được kích hoạt. Ví dụ: đối với kho kiến thức riêng tư, có thể chọn các chiến lược xử lý dữ liệu và kiểm soát truy cập nghiêm ngặt hơn để bảo vệ an toàn và quyền riêng tư của thông tin nhạy cảm.">
          <InfoCircleOutlined style="margin-left: 8px; color: var(--gray-500); cursor: help;" />
        </a-tooltip>
      </div>

      <div
        v-if="['chroma', 'milvus'].includes(newDatabase.kb_type)"
        class="reranker-config"
      >
        <div class="reranker-row">
          <div class="reranker-title">
            <span>Bật sắp xếp lại (Rerank)</span>
            <a-tooltip title="Sử dụng mô hình Cross-Encoder để sắp xếp lại các tài liệu ứng viên sau khi truy xuất vector, giúp nâng cao chất lượng kết quả.">
              <QuestionCircleOutlined class="hint-icon" />
            </a-tooltip>
          </div>
          <a-switch
            v-model:checked="newDatabase.reranker.enabled"
            :disabled="rerankerOptions.length === 0"
          />
        </div>

        <transition name="fade">
          <div v-if="newDatabase.reranker.enabled" class="reranker-form">
            <div class="form-field">
              <label>Mô hình sắp xếp lại (Reranker)</label>
              <a-select
                v-model:value="newDatabase.reranker.model"
                :options="rerankerOptions"
                placeholder="Chọn mô hình sắp xếp lại"
                :disabled="rerankerOptions.length === 0"
              />
              <p class="field-hint" v-if="rerankerOptions.length === 0">
                Chưa có mô hình khả dụng, vui lòng thêm trong cấu hình hệ thống.
              </p>
            </div>

            <div class="form-grid">
              <div class="form-field">
                <label>Số lượng truy xuất (Top K)</label>
                <a-input-number
                  v-model:value="newDatabase.reranker.recall_top_k"
                  :min="10"
                  :max="200"
                  :step="5"
                  style="width: 100%;"
                />
                <p class="field-hint">Số lượng ứng viên được giữ lại trong giai đoạn truy xuất vector</p>
              </div>
              <div class="form-field">
                <label>Số lượng trả về cuối cùng</label>
                <a-input-number
                  v-model:value="newDatabase.reranker.final_top_k"
                  :min="1"
                  :max="100"
                  style="width: 100%;"
                />
                <p class="field-hint">Số lượng tài liệu trả về cho frontend sau khi sắp xếp lại</p>
              </div>
            </div>
          </div>
        </transition>
      </div>
      <template #footer>
        <a-button key="back" @click="cancelCreateDatabase">Hủy</a-button>
        <a-button key="submit" type="primary" :loading="state.creating" @click="createDatabase">Tạo</a-button>
      </template>
    </a-modal>

    <!-- 加载状态 -->
    <div v-if="state.loading" class="loading-container">
      <a-spin size="large" />
      <p>Đang tải kho kiến thức...</p>
    </div>

    <!-- 数据库列表 -->
    <div v-else class="databases">
      <div
        v-for="database in databases"
        :key="database.db_id"
        class="database dbcard"
        @click="navigateToDatabase(database.db_id)">
        <!-- 私有知识库锁定图标 -->
        <LockOutlined
          v-if="database.metadata?.is_private"
          class="private-lock-icon"
          title="Kho kiến thức riêng tư"
        />
        <div class="top">
          <div class="icon">
            <component :is="getKbTypeIcon(database.kb_type || 'lightrag')" />
          </div>
          <div class="info">
            <h3>{{ database.name }}</h3>
            <p>
              <span>{{ database.files ? Object.keys(database.files).length : 0 }} tài liệu</span>
              <span class="created-time-inline" v-if="database.created_at">
                • {{ formatCreatedTime(database.created_at) }}
              </span>
            </p>
          </div>
        </div>
        <!-- <a-tooltip :title="database.description || '暂无描述'">
          <p class="description">{{ database.description || '暂无描述' }}</p>
        </a-tooltip> -->
        <p class="description">{{ database.description || 'Chưa có mô tả' }}</p>
        <div class="tags">
          <a-tag color="blue" v-if="database.embed_info?.name">{{ database.embed_info.name }}</a-tag>
          <!-- <a-tag color="green" v-if="database.embed_info?.dimension">{{ database.embed_info.dimension }}</a-tag> -->
          <a-tag
            :color="getKbTypeColor(database.kb_type || 'lightrag')"
            class="kb-type-tag"
            size="small"
          >
            {{ getKbTypeLabel(database.kb_type || 'lightrag') }}
          </a-tag>
          </div>

        <!-- <button @click="deleteDatabase(database.collection_name)">删除</button> -->
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, reactive, watch, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router';
import { useConfigStore } from '@/stores/config';
import { message } from 'ant-design-vue'
import { Database, Zap, FileDigit,  Waypoints, Building2, BookText } from 'lucide-vue-next';
import { LockOutlined, InfoCircleOutlined, QuestionCircleOutlined } from '@ant-design/icons-vue';
import { databaseApi, typeApi } from '@/apis/knowledge_api';
import HeaderComponent from '@/components/HeaderComponent.vue';
import ModelSelectorComponent from '@/components/ModelSelectorComponent.vue';
import dayjs, { parseToShanghai } from '@/utils/time';

const route = useRoute()
const router = useRouter()
const databases = ref([])
const configStore = useConfigStore()

const state = reactive({
  loading: false,
  creating: false,
  openNewDatabaseModel: false,
})

const embedModelOptions = computed(() => {
  return Object.keys(configStore.config?.embed_model_names || {}).map(key => ({
    label: `${key} (${configStore.config?.embed_model_names[key]?.dimension})`,
    value: key,
  }))
})

// 语言选项（值使用英文，以保证后端/LightRAG 兼容；标签为中英文方便理解）
const languageOptions = [
  { label: '英语 English', value: 'English' },
  { label: '中文 Chinese', value: 'Chinese' },
  { label: 'Tiếng Việt Vietnamese', value: 'Vietnamese' },
  { label: '日语 Japanese', value: 'Japanese' },
  { label: '韩语 Korean', value: 'Korean' },
  { label: '德语 German', value: 'German' },
  { label: '法语 French', value: 'French' },
  { label: '西班牙语 Spanish', value: 'Spanish' },
  { label: '葡萄牙语 Portuguese', value: 'Portuguese' },
  { label: '俄语 Russian', value: 'Russian' },
  { label: '阿拉伯语 Arabic', value: 'Arabic' },
  { label: '印地语 Hindi', value: 'Hindi' },
]

const createEmptyDatabaseForm = () => ({
  name: '',
  description: '',
  embed_model_name: configStore.config?.embed_model,
  kb_type: 'chroma',
  is_private: false,
  storage: '',
  language: 'English',
  llm_info: {
    provider: '',
    model_name: ''
  },
  reranker: {
    enabled: false,
    model: '',
    recall_top_k: 50,
    final_top_k: 10,
  }
})

const newDatabase = reactive(createEmptyDatabaseForm())

const rerankerOptions = computed(() =>
  Object.entries(configStore?.config?.reranker_names || {}).map(([value, info]) => ({
    label: info?.name || value,
    value
  }))
)

const isVectorKb = computed(() => ['chroma', 'milvus'].includes(newDatabase.kb_type))

const llmModelSpec = computed(() => {
  const provider = newDatabase.llm_info?.provider || ''
  const modelName = newDatabase.llm_info?.model_name || ''
  if (provider && modelName) {
    return `${provider}/${modelName}`
  }
  return ''
})

// 支持的知识库类型
const supportedKbTypes = ref({})

// 加载支持的知识库类型
const loadSupportedKbTypes = async () => {
  try {
    const data = await typeApi.getKnowledgeBaseTypes()
    supportedKbTypes.value = data.kb_types
    console.log('Các loại kho kiến thức được hỗ trợ:', supportedKbTypes.value)
  } catch (error) {
    console.error('Tải loại kho kiến thức thất bại:', error)
    // Nếu tải thất bại, đặt loại mặc định
    supportedKbTypes.value = {
      lightrag: {
        description: "Kho kiến thức dựa trên truy xuất đồ thị, hỗ trợ xây dựng quan hệ thực thể và truy vấn phức tạp",
        class_name: "LightRagKB"
      }
    }
  }
}

// 重排序模型信息现在直接从 configStore.config.reranker_names 获取，无需单独加载

const loadDatabases = () => {
  state.loading = true
  // loadGraph()
  databaseApi.getDatabases()
    .then(data => {
      console.log(data)
      // 按照创建时间排序，最新的在前面
      databases.value = data.databases.sort((a, b) => {
        const timeA = parseToShanghai(a.created_at)
        const timeB = parseToShanghai(b.created_at)
        if (!timeA && !timeB) return 0
        if (!timeA) return 1
        if (!timeB) return -1
        return timeB.valueOf() - timeA.valueOf() // 降序排列，最新的在前面
      })
      state.loading = false
    })
    .catch(error => {
      console.error('Tải danh sách cơ sở dữ liệu thất bại:', error);
      if (error.message.includes('权限')) {
        message.error('Cần quyền quản trị viên để truy cập kho kiến thức')
      }
      state.loading = false
    })
}

const resetNewDatabase = () => {
  Object.assign(newDatabase, createEmptyDatabaseForm())
}

const cancelCreateDatabase = () => {
  state.openNewDatabaseModel = false
}

// 知识库类型相关工具方法
const getKbTypeLabel = (type) => {
  const labels = {
    lightrag: 'LightRAG',
    chroma: 'Chroma',
    milvus: 'Milvus',
    llamaindex: 'LlamaIndex'
  }
  return labels[type] || type
}

const getKbTypeIcon = (type) => {
  const icons = {
    lightrag: Waypoints,
    chroma: FileDigit,
    milvus: Building2,
    llamaindex: BookText
  }
  return icons[type] || Database
}

// const getKbTypeDescription = (type) => {
//   const descriptions = {
//     lightrag: '🔥 图结构索引 • 智能查询 • 关系挖掘 • 复杂推理',
//     chroma: '⚡ 轻量向量 • 快速开发 • 本地部署 • 简单易用',
//     milvus: '🚀 生产级 • 高性能 • 分布式 • 企业级部署'
//   }
//   return descriptions[type] || ''
// }

const getKbTypeAlertType = (type) => {
  const types = {
    lightrag: 'info',
    chroma: 'success',
    milvus: 'warning'
  }
  return types[type] || 'info'
}

const getKbTypeColor = (type) => {
  const colors = {
    lightrag: 'purple',
    chroma: 'orange',
    milvus: 'red',
    llamaindex: 'green'
  }
  return colors[type] || 'blue'
}

const getKbTypeFeature = (type) => {
  const features = {
    lightrag: 'Chỉ mục cấu trúc đồ thị',
    chroma: 'Vector nhẹ',
    milvus: 'Triển khai cấp sản xuất',
    llamaindex: 'Framework linh hoạt'
  }
  return features[type] || ''
}

// 格式化创建时间
const formatCreatedTime = (createdAt) => {
  if (!createdAt) return ''
  const parsed = parseToShanghai(createdAt)
  if (!parsed) return ''

  const today = dayjs().startOf('day')
  const createdDay = parsed.startOf('day')
  const diffInDays = today.diff(createdDay, 'day')

  if (diffInDays === 0) {
    return 'Tạo hôm nay'
  }
  if (diffInDays === 1) {
    return 'Tạo hôm qua'
  }
  if (diffInDays < 7) {
    return `${diffInDays} ngày trước`
  }
  if (diffInDays < 30) {
    const weeks = Math.floor(diffInDays / 7)
    return `${weeks} tuần trước`
  }
  if (diffInDays < 365) {
    const months = Math.floor(diffInDays / 30)
    return `${months} tháng trước`
  }
  const years = Math.floor(diffInDays / 365)
    return `${years} năm trước`
}

// Xử lý thay đổi loại kho kiến thức
const handleKbTypeChange = (type) => {
  console.log('Thay đổi loại kho kiến thức:', type)
  resetNewDatabase()
  newDatabase.kb_type = type
  if (!['chroma', 'milvus'].includes(type)) {
    newDatabase.reranker.enabled = false
  }
}

// Xử lý chọn LLM
const handleLLMSelect = (spec) => {
  console.log('Chọn LLM:', spec)
  if (typeof spec !== 'string' || !spec) return

  const index = spec.indexOf('/')
  const provider = index !== -1 ? spec.slice(0, index) : ''
  const modelName = index !== -1 ? spec.slice(index + 1) : ''

  newDatabase.llm_info.provider = provider
  newDatabase.llm_info.model_name = modelName
}

const createDatabase = () => {
  if (!newDatabase.name?.trim()) {
    message.error('Tên cơ sở dữ liệu không được để trống')
    return
  }

  if (!newDatabase.kb_type) {
    message.error('Vui lòng chọn loại kho kiến thức')
    return
  }

  state.creating = true

  const requestData = {
    database_name: newDatabase.name.trim(),
    description: newDatabase.description?.trim() || '',
    embed_model_name: newDatabase.embed_model_name || configStore.config.embed_model,
    kb_type: newDatabase.kb_type,
    additional_params: {
      is_private: newDatabase.is_private || false
    }
  }

  // 添加类型特有的配置
  if (newDatabase.kb_type === 'chroma' || newDatabase.kb_type === 'milvus') {
    if (newDatabase.storage) {
      requestData.additional_params.storage = newDatabase.storage
    }

    if (newDatabase.reranker.enabled) {
      if (!newDatabase.reranker.model) {
        message.error('Vui lòng chọn mô hình sắp xếp lại')
        state.creating = false
        return
      }
      requestData.additional_params.reranker_config = {
        enabled: true,
        model: newDatabase.reranker.model,
        recall_top_k: Number(newDatabase.reranker.recall_top_k) || 50,
        final_top_k: Number(newDatabase.reranker.final_top_k) || 10,
      }
    }
  }

  if (newDatabase.kb_type === 'lightrag') {
    requestData.additional_params.language = newDatabase.language || 'English'
    // 添加LLM信息到请求数据
    if (newDatabase.llm_info.provider && newDatabase.llm_info.model_name) {
      requestData.llm_info = {
        provider: newDatabase.llm_info.provider,
        model_name: newDatabase.llm_info.model_name
      }
    }
  }

  databaseApi.createDatabase(requestData)
    .then(data => {
      console.log('Tạo thành công:', data)
      loadDatabases()
      resetNewDatabase()
      message.success('Tạo thành công')
    })
    .catch(error => {
      console.error('Tạo cơ sở dữ liệu thất bại:', error)
      message.error(error.message || 'Tạo thất bại')
    })
    .finally(() => {
      state.creating = false
      state.openNewDatabaseModel = false
    })
}

const navigateToDatabase = (databaseId) => {
  router.push({ path: `/database/${databaseId}` });
};

watch(() => newDatabase.reranker.enabled, (enabled) => {
  if (
    enabled &&
    !newDatabase.reranker.model &&
    rerankerOptions.value.length > 0
  ) {
    newDatabase.reranker.model = rerankerOptions.value[0].value
  }
})

watch(rerankerOptions, (options) => {
  if (!newDatabase.reranker.enabled || options.length === 0) {
    return
  }
  const exists = options.some(option => option.value === newDatabase.reranker.model)
  if (!exists) {
    newDatabase.reranker.model = options[0].value
  }
})

watch(isVectorKb, (isVector) => {
  if (!isVector) {
    newDatabase.reranker.enabled = false
  }
})

watch(
  () => newDatabase.reranker.final_top_k,
  (value) => {
    if (!newDatabase.reranker.enabled) return
    if (value > newDatabase.reranker.recall_top_k) {
      newDatabase.reranker.recall_top_k = value
    }
  }
)

watch(() => route.path, (newPath, oldPath) => {
  if (newPath === '/database') {
    loadDatabases();
  }
});

onMounted(() => {
  loadSupportedKbTypes()
  loadDatabases()
  // 重排序模型信息现在直接从 configStore 获取，无需单独加载
})

</script>

<style lang="less" scoped>
.new-database-modal {
  .kb-type-guide {
    margin: 12px 0;
  }

  .privacy-config {
    display: flex;
    align-items: center;
    margin-bottom: 12px;
  }

  .reranker-config {
    border: 1px solid var(--gray-200);
    border-radius: 12px;
    padding: 16px;
    margin-top: 16px;
    background: #fafafa;

    .reranker-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;

      .reranker-title {
        display: flex;
        align-items: center;
        gap: 6px;
        font-weight: 500;
        color: var(--gray-800);
      }

      .hint-icon {
        color: var(--gray-500);
        cursor: help;
      }
    }

    .reranker-form {
      display: flex;
      flex-direction: column;
      gap: 16px;

      .form-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 16px;

        @media (max-width: 768px) {
          grid-template-columns: 1fr;
        }
      }

      .form-field {
        label {
          display: block;
          font-size: 14px;
          margin-bottom: 8px;
          color: var(--gray-700);
        }

        .field-hint {
          margin-top: 6px;
          font-size: 12px;
          color: var(--gray-500);
        }
      }
    }
  }

  .kb-type-cards {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
    margin: 16px 0;

    @media (max-width: 768px) {
      grid-template-columns: 1fr;
      gap: 12px;
    }

    .kb-type-card {
      border: 2px solid #f0f0f0;
      border-radius: 12px;
      padding: 20px;
      cursor: pointer;
      transition: all 0.3s ease;
      background: white;
      position: relative;
      overflow: hidden;

      &:hover {
        border-color: var(--main-color);
      }

      // 为不同知识库类型设置不同的悬停颜色
      &:nth-child(1):hover {
        border-color: #d3adf7;
      }

      &:nth-child(2):hover {
        border-color: #ffd591;
      }

      &:nth-child(3):hover {
        border-color: #ffadd2;
      }

      &.active {
        border-color: var(--main-color);
        background: #f8faff;

        .type-icon {
          color: var(--main-color);
        }

        .feature-tag {
          background: rgba(24, 144, 255, 0.1);
          color: var(--main-color);
        }
      }

      // 为不同知识库类型设置不同的主题色
      &:nth-child(1) {
        &.active {
          border-color: #d3adf7;
          background: #f9f0ff;

          .type-icon {
            color: #722ed1;
          }

          .feature-tag {
            background: rgba(114, 46, 209, 0.1);
            color: #722ed1;
          }
        }
      }

      &:nth-child(2) {
        &.active {
          border-color: #ffd591;
          background: #fff7e6;

          .type-icon {
            color: #fa8c16;
          }

          .feature-tag {
            background: rgba(250, 140, 22, 0.1);
            color: #fa8c16;
          }
        }
      }

      &:nth-child(3) {
        &.active {
          border-color: #ffadd2;
          background: #fff1f0;

          .type-icon {
            color: #f5222d;
          }

          .feature-tag {
            background: rgba(245, 34, 45, 0.1);
            color: #f5222d;
          }
        }
      }

      .card-header {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 12px;

        .type-icon {
          width: 24px;
          height: 24px;
          color: var(--main-color);
          flex-shrink: 0;
        }

        .type-title {
          font-size: 16px;
          font-weight: 600;
          color: var(--gray-800);
        }
      }

      .card-description {
        font-size: 13px;
        color: var(--gray-600);
        line-height: 1.5;
        margin-bottom: 12px;
        // min-height: 40px;
      }

      .card-features {
        .feature-tag {
          display: inline-block;
          padding: 4px 8px;
          background: rgba(24, 144, 255, 0.1);
          color: var(--main-color);
          border-radius: 6px;
          font-size: 12px;
          font-weight: 500;
        }
      }
    }
  }

  .chunk-config {
    margin-top: 16px;
    padding: 12px 16px;
    background-color: #fafafa;
    border-radius: 6px;
    border: 1px solid #f0f0f0;

    h3 {
      margin-top: 0;
      margin-bottom: 12px;
      color: var(--gray-800);
    }

    .chunk-params {
      display: flex;
      flex-direction: column;
      gap: 12px;

      .param-row {
        display: flex;
        align-items: center;
        gap: 12px;

        label {
          min-width: 80px;
          font-weight: 500;
          color: var(--gray-700);
        }

        .param-hint {
          font-size: 12px;
          color: var(--gray-500);
          margin-left: 8px;
        }
      }
    }
  }
}

.database-container {
  .databases {
    .database {
      .top {
        .info {
          h3 {
            display: flex;
            align-items: center;
            gap: 8px;
            flex-wrap: wrap;

            .kb-type-tag {
              margin-left: auto;
            }
          }
        }
      }
    }
  }
}
.database-actions, .document-actions {
  margin-bottom: 20px;
}
.databases {
  padding: 20px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}

.database, .graphbase {
  background: linear-gradient(145deg, #ffffff 0%, #fafbfc 100%);
  box-shadow:
    0px 1px 2px 0px rgba(16,24,40,.06),
    inset 0px 1px 0px 0px rgba(255,255,255,.6);
  border: 1px solid rgba(233, 236, 239, 0.6);
  transition: none;
  position: relative;
}

.dbcard, .database {
  width: 100%;
  padding: 24px;
  border-radius: 16px;
  height: 180px;
  cursor: pointer;
  display: flex;
  flex-direction: column;
  position: relative; // 为绝对定位的锁定图标提供参考
  overflow: hidden;

  .private-lock-icon {
    position: absolute;
    top: 20px;
    right: 20px;
    color: var(--gray-600);
    background: linear-gradient(135deg, rgba(255,255,255,0.9) 0%, rgba(248,250,252,0.9) 100%);
    font-size: 12px;
    border-radius: 8px;
    padding: 6px;
    z-index: 2;
    box-shadow: 0px 2px 4px rgba(0,0,0,0.1);
    border: 1px solid rgba(229, 231, 235, 0.5);
  }

  
  .top {
    display: flex;
    align-items: center;
    height: 54px;
    margin-bottom: 14px;

    .icon {
      width: 54px;
      height: 54px;
      font-size: 26px;
      margin-right: 14px;
      display: flex;
      justify-content: center;
      align-items: center;
      background: var(--main-30);
      border-radius: 12px;
      border: 1px solid rgba(1, 97, 121, 0.05);
      color: var(--main-color);
      position: relative;
    }

    .info {
      h3, p {
        margin: 0;
        color: black;
      }

      h3 {
        font-size: 17px;
        font-weight: 600;
        letter-spacing: -0.02em;
        line-height: 1.4;
      }

      p {
        color: var(--gray-700);
        font-size: 13px;
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-top: 4px;
        font-weight: 400;

        .created-time-inline {
          color: var(--gray-500);
          font-size: 11px;
          font-weight: 400;
          background: var(--gray-50);
          padding: 2px 6px;
          border-radius: 4px;
        }
      }
    }
  }

  .description {
    color: var(--gray-600);
    overflow: hidden;
    display: -webkit-box;
    line-clamp: 2;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    text-overflow: ellipsis;
    margin-bottom: 12px;
    font-size: 13px;
    line-height: 1.5;
    font-weight: 400;
    flex: 1;
  }


}

.database-empty {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100%;
  flex-direction: column;
  color: var(--gray-900);
}

.database-container {
  padding: 0;
}

.loading-container {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 300px;
  gap: 16px;
}

.new-database-modal {
  h3 {
    margin-top: 10px;
  }
}
</style>
