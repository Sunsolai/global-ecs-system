// 行业 UI 配置（来自 GET /api/industry/ui）
export interface IndustryUi {
  industry_id: string
  display_name: string
  brand_name: string
  welcome_title: string
  welcome_message: string
  platform_title?: string
  cli_title?: string
  assistant_avatar?: string
  quick_questions: string[]
}
