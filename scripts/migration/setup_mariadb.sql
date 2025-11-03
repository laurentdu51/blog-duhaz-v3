-- Script de configuration de la base de données MariaDB pour le blog Duhaz
-- À exécuter sur le conteneur MariaDB

-- Créer la base de données
CREATE DATABASE IF NOT EXISTS duhaz_blog CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Créer l'utilisateur
CREATE USER IF NOT EXISTS 'duhaz_user'@'%' IDENTIFIED BY 'REDACTED_securise';

-- Donner tous les privilèges sur la base de données
GRANT ALL PRIVILEGES ON duhaz_blog.* TO 'duhaz_user'@'%';

-- Appliquer les changements
FLUSH PRIVILEGES;

-- Afficher les bases de données
SHOW DATABASES;

-- Vérifier les utilisateurs
SELECT User, Host FROM mysql.user WHERE User = 'duhaz_user';
