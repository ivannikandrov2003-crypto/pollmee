<script setup>
import { computed } from "vue";
import SideDrawer from "./SideDrawer.vue";
import { profileSections, profileValue } from "../utils/profileSections";

const props = defineProps({
  respondents: { type: Array, default: () => [] },
  open: Boolean,
});
defineEmits(["close"]);
const profiles = computed(() => props.respondents.map((item) => ({
  ...item,
  sections: profileSections(item.profile),
})));
</script>

<template>
  <SideDrawer
    :open="open"
    title="Респонденты"
    title-id="respondent-profiles-title"
    :eyebrow="`Поле исследования · ${respondents.length}`"
    @close="$emit('close')"
  >
    <div class="respondent-list">
      <article v-for="item in profiles" :key="item.id" class="respondent-card">
        <div class="respondent-overview">
          <span class="avatar">{{ item.label.replace('Респондент ', '') }}</span>
          <div>
          <strong>{{ item.label }}</strong>
          <p>{{ item.gender }}, {{ item.age_group }}</p>
          <small>{{ item.region }} · {{ item.profession }}</small>
          </div>
        </div>
        <dl class="profile-highlights">
          <template v-for="[label, path] in [['Доход', 'socioeconomics.personal_income'], ['Работа', 'socioeconomics.work_format'], ['Тип покупателя', 'consumer_style.buyer_type']]" :key="path">
            <div v-if="profileValue(item.profile, path)"><dt>{{ label }}</dt><dd>{{ profileValue(item.profile, path) }}</dd></div>
          </template>
        </dl>
        <details v-if="item.sections.length" class="profile-details">
          <summary>Подробнее о респонденте</summary>
          <div v-if="item.quality_warnings?.length" class="profile-warning">
            <strong>Есть данные, требующие уточнения</strong>
            <ul><li v-for="message in item.quality_warnings" :key="message">{{ message }}</li></ul>
          </div>
          <section v-for="section in item.sections" :key="section.title" class="profile-section">
            <h3>{{ section.title }}</h3>
            <dl><div v-for="row in section.rows" :key="row.label"><dt>{{ row.label }}</dt><dd>{{ row.value }}</dd></div></dl>
          </section>
        </details>
      </article>
    </div>
  </SideDrawer>
</template>
