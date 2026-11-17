import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import MainLayout from '../layouts/MainLayout'
import AuthLayout from '../layouts/AuthLayout'
import RequireAuth from './RequireAuth'
import { useAuth } from '../context/AuthContext'
import { PageLoader } from '../components/ui/Feedback'
import HomePage from '../pages/HomePage'

// Страницы загружаются по мере перехода — первая загрузка сайта быстрее
const ProductsPage = lazy(() => import('../pages/ProductsPage'))
const ProductDetailPage = lazy(() => import('../pages/ProductDetailPage'))
const ServicesPage = lazy(() => import('../pages/ServicesPage'))
const ServiceDetailPage = lazy(() => import('../pages/ServiceDetailPage'))
const PostsPage = lazy(() => import('../pages/PostsPage'))
const PostDetailPage = lazy(() => import('../pages/PostDetailPage'))
const CategoriesPage = lazy(() => import('../pages/CategoriesPage'))
const SearchPage = lazy(() => import('../pages/SearchPage'))
const ImageSearchPage = lazy(() => import('../pages/ImageSearchPage'))
const LoginPage = lazy(() => import('../pages/LoginPage'))
const RegisterPage = lazy(() => import('../pages/RegisterPage'))
const ForgotPasswordPage = lazy(() => import('../pages/ForgotPasswordPage'))
const ProfilePage = lazy(() => import('../pages/ProfilePage'))
const EditProfilePage = lazy(() => import('../pages/EditProfilePage'))
const MyListingsPage = lazy(() => import('../pages/MyListingsPage'))
const NewListingPage = lazy(() => import('../pages/NewListingPage'))
const CreateProductPage = lazy(() => import('../pages/CreateProductPage'))
const CreateServicePage = lazy(() => import('../pages/CreateServicePage'))
const CreatePostPage = lazy(() => import('../pages/CreatePostPage'))
const FavoritesPage = lazy(() => import('../pages/FavoritesPage'))
const NotificationsPage = lazy(() => import('../pages/NotificationsPage'))
const SavedSearchesPage = lazy(() => import('../pages/SavedSearchesPage'))
const BookingsPage = lazy(() => import('../pages/BookingsPage'))
const ChatListPage = lazy(() => import('../pages/ChatListPage'))
const ChatDetailPage = lazy(() => import('../pages/ChatDetailPage'))
const NotFoundPage = lazy(() => import('../pages/NotFoundPage'))

const privatePage = (page) => <RequireAuth>{page}</RequireAuth>

export default function AppRoutes() {
  const { checking } = useAuth()

  // После F5 сначала восстанавливаем вход (один запрос по cookie).
  // Иначе страницы успели бы загрузить данные как гость (например, без "моего" лайка).
  if (checking) return <PageLoader />

  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route element={<MainLayout />}>
          <Route index element={<HomePage />} />

          <Route path="categories" element={<CategoriesPage />} />
          <Route path="search" element={<SearchPage />} />
          <Route path="search/image" element={<ImageSearchPage />} />

          <Route path="products" element={<ProductsPage />} />
          <Route path="products/new" element={privatePage(<CreateProductPage />)} />
          <Route path="products/:id" element={<ProductDetailPage />} />
          <Route path="products/:id/edit" element={privatePage(<CreateProductPage />)} />

          <Route path="services" element={<ServicesPage />} />
          <Route path="services/new" element={privatePage(<CreateServicePage />)} />
          <Route path="services/:id" element={<ServiceDetailPage />} />
          <Route path="services/:id/edit" element={privatePage(<CreateServicePage />)} />

          <Route path="posts" element={<PostsPage />} />
          <Route path="posts/new" element={privatePage(<CreatePostPage />)} />
          <Route path="posts/:id" element={<PostDetailPage />} />
          <Route path="posts/:id/edit" element={privatePage(<CreatePostPage />)} />

          <Route path="new" element={privatePage(<NewListingPage />)} />
          <Route path="my" element={privatePage(<MyListingsPage />)} />
          <Route path="favorites" element={privatePage(<FavoritesPage />)} />

          <Route path="profile" element={privatePage(<ProfilePage />)} />
          <Route path="profile/edit" element={privatePage(<EditProfilePage />)} />
          <Route path="users/:profileId" element={<ProfilePage />} />

          <Route path="messages" element={privatePage(<ChatListPage />)} />
          <Route path="notifications" element={privatePage(<NotificationsPage />)} />
          <Route path="saved-searches" element={privatePage(<SavedSearchesPage />)} />
          <Route path="bookings" element={privatePage(<BookingsPage />)} />

          <Route path="*" element={<NotFoundPage />} />
        </Route>

        {/* Чат без подвала: переписка занимает весь экран */}
        <Route element={<MainLayout hideFooter />}>
          <Route path="messages/:conversationId" element={privatePage(<ChatDetailPage />)} />
        </Route>

        <Route element={<AuthLayout />}>
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
          <Route path="forgot-password" element={<ForgotPasswordPage />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
