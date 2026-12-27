import { createRouter, createWebHistory } from 'vue-router'
import Dashboard from '../views/Dashboard.vue'
import Players from '../views/Players.vue'
import PlayerDetail from '../views/PlayerDetail.vue'
import Rankings from '../views/Rankings.vue'
import Events from '../views/Events.vue'
import EventDetail from '../views/EventDetail.vue'
import SeasonTournaments from '../views/SeasonTournaments.vue'
import EditionBracket from '../views/EditionBracket.vue'
import Predict from '../views/Predict.vue'
import Live from '../views/Live.vue'
import Login from '../views/Login.vue'
import PersonalCenter from '../views/PersonalCenter.vue'
import News from '../views/News.vue'
import H2H from '../views/H2H.vue'
import MatchPreview from '../views/MatchPreview.vue'
// 每种统计图单独成页
import Titles from '../views/charts/Titles.vue'
import WorldNo1 from '../views/charts/WorldNo1.vue'
import TripleCrown from '../views/charts/TripleCrown.vue'
import Nationality from '../views/charts/Nationality.vue'
import PrizeTrend from '../views/charts/PrizeTrend.vue'

const routes = [
  { path: '/', name: 'Dashboard', component: Dashboard },
  { path: '/charts/titles', name: 'Titles', component: Titles },
  { path: '/charts/world-no1', name: 'WorldNo1', component: WorldNo1 },
  { path: '/charts/triple-crown', name: 'TripleCrown', component: TripleCrown },
  { path: '/charts/nationality', name: 'Nationality', component: Nationality },
  { path: '/charts/prize-trend', name: 'PrizeTrend', component: PrizeTrend },
  { path: '/players', name: 'Players', component: Players },
  { path: '/players/:id', name: 'PlayerDetail', component: PlayerDetail },
  { path: '/rankings', name: 'Rankings', component: Rankings },
  { path: '/events', name: 'Events', component: Events },
  { path: '/events/:id', name: 'EventDetail', component: EventDetail },
  { path: '/seasons', name: 'Seasons', component: SeasonTournaments },
  { path: '/editions/:editionId', name: 'EditionBracket', component: EditionBracket },
  { path: '/h2h', name: 'H2H', component: H2H },
  { path: '/news', name: 'News', component: News },
  { path: '/predict', name: 'Predict', component: Predict },
  { path: '/preview', name: 'MatchPreview', component: MatchPreview },
  { path: '/live', name: 'Live', component: Live },
  { path: '/login', name: 'Login', component: Login },
  { path: '/center', name: 'PersonalCenter', component: PersonalCenter },
]

export default createRouter({ history: createWebHistory(), routes })
